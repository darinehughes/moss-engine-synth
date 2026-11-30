"""Local, data-only recall of complete sounds in an explicitly chosen directory.

No default path or home-directory fallback is used. Reading a missing library
does not create it. The UI supplies its user-data directory / 'sounds'.
"""
import hashlib
import os
from pathlib import Path
import re
import stat

from .pipeline import Pipeline, load_pipeline, save_pipeline


MAX_ENTRIES = 1024


def _linked(info):
    # Windows junctions/reparse points also redirect paths without presenting
    # as ordinary symlinks. Refuse both rather than following user-data links.
    return stat.S_ISLNK(info.st_mode) or bool(getattr(info, 'st_file_attributes', 0) & 0x400)


class SoundLibrary:
    def __init__(self, directory):
        path = Path(directory)
        if '..' in path.parts:
            raise ValueError('Sound library paths cannot contain parent traversal.')
        self.directory = path.absolute()

    def _directory_ready(self, *, create=False):
        """Validate the supplied path and its existing ancestors without following links."""
        for path in reversed((self.directory, *self.directory.parents)):
            try:
                info = path.lstat()
            except FileNotFoundError:
                continue
            if _linked(info):
                raise ValueError('Sound library directories cannot be symbolic links or reparse points.')
            if not stat.S_ISDIR(info.st_mode):
                raise ValueError('Sound library path must be a directory.')
        if create:
            self.directory.mkdir(parents=True, exist_ok=True)
            return self._directory_ready()
        return self.directory.exists()

    def save(self, pipeline):
        if not isinstance(pipeline, Pipeline):
            raise ValueError('Expected a validated MES pipeline.')
        slug = re.sub(r'[^a-z0-9]+', '-', pipeline.name.lower()).strip('-')[:32] or 'sound'
        suffix = hashlib.sha256(pipeline.name.encode('utf-8')).hexdigest()[:32]
        path = self.directory / f'{slug}-{suffix}.json'
        self._directory_ready(create=True)
        try:
            info = path.lstat()
        except FileNotFoundError:
            pass
        else:
            if _linked(info) or not stat.S_ISREG(info.st_mode):
                raise ValueError('Saved sounds must be regular files, not links or directories.')
        save_pipeline(path, pipeline)
        return path

    def list(self):
        good, warnings = [], []
        try:
            if not self._directory_ready():
                return good, warnings
            with os.scandir(self.directory) as entries:
                for index, entry in enumerate(entries):
                    if index >= MAX_ENTRIES:
                        warnings.append(f'Sound library scan stopped after {MAX_ENTRIES} entries.')
                        break
                    if Path(entry.name).suffix.lower() != '.json':
                        continue
                    path = self.directory / entry.name
                    try:
                        info = entry.stat(follow_symlinks=False)
                        if _linked(info):
                            raise ValueError('Symbolic links and reparse points are not loaded.')
                        if not stat.S_ISREG(info.st_mode):
                            continue
                        good.append((path, load_pipeline(path)))
                    except (OSError, ValueError) as error:
                        warnings.append(f'{entry.name}: {error}')
        except (OSError, ValueError) as error:
            warnings.append(f'Sound library: {error}')
        good.sort(key=lambda item: (item[1].name.casefold(), item[1].name, item[0].name))
        warnings.sort()
        return good, warnings
