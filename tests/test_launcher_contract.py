"""Opt-in native launcher tests; every child is a hidden, audio-free C probe.

Set MES_LAUNCHER_BUILD_INFO to the launcher-build.json produced by
packaging/windows/build_launcher.ps1. Tests use that existing compiler once,
with one process and no installs. Ordinary cross-platform suites skip them.
"""
import json
import os
from pathlib import Path
import random
import shutil
import struct
import subprocess
import tempfile
import unittest


PROBE_SOURCE = r'''
#define WIN32_LEAN_AND_MEAN
#include <windows.h>
#include <stdlib.h>
#include <wchar.h>

static int emit(const wchar_t *text) {
    int count = WideCharToMultiByte(CP_UTF8, 0, text, -1, NULL, 0, NULL, NULL);
    char *bytes;
    DWORD length, written;
    HANDLE output = GetStdHandle(STD_OUTPUT_HANDLE);
    if (count <= 0) return 0;
    bytes = (char *)malloc((size_t)count);
    if (!bytes) return 0;
    WideCharToMultiByte(CP_UTF8, 0, text, -1, bytes, count, NULL, NULL);
    length = (DWORD)count - 1;
    if (!WriteFile(output, &length, sizeof(length), &written, NULL) ||
        !WriteFile(output, bytes, length, &written, NULL)) { free(bytes); return 0; }
    free(bytes);
    return 1;
}

int wmain(int count, wchar_t **arguments) {
    const wchar_t *names[] = {L"TCL_LIBRARY", L"TK_LIBRARY", L"PYTHONDONTWRITEBYTECODE",
                             L"OPENBLAS_NUM_THREADS", L"OMP_NUM_THREADS", L"MKL_NUM_THREADS"};
    wchar_t *value = (wchar_t *)calloc(32768, sizeof(wchar_t));
    DWORD argc = (DWORD)count, written;
    int index;
    if (!value) return 90;
    if (!WriteFile(GetStdHandle(STD_OUTPUT_HANDLE), &argc, sizeof(argc), &written, NULL)) return 91;
    for (index = 0; index < count; ++index) if (!emit(arguments[index])) return 92;
    if (!GetCurrentDirectoryW(32768, value) || !emit(value)) return 93;
    for (index = 0; index < 6; ++index) {
        value[0] = L'\0';
        GetEnvironmentVariableW(names[index], value, 32768);
        if (!emit(value)) return 94;
    }
    free(value);
    WriteFile(GetStdHandle(STD_ERROR_HANDLE), "probe-stderr", 12, &written, NULL);
    return 37;
}
'''


def read_probe(data):
    offset = 4
    count = struct.unpack_from('<I', data)[0]
    values = []
    for _ in range(count + 7):
        length = struct.unpack_from('<I', data, offset)[0]
        offset += 4
        values.append(data[offset:offset + length].decode('utf-8'))
        offset += length
    if offset != len(data):
        raise AssertionError('Unexpected native probe output length.')
    return values[:count], values[count], values[count + 1:]


@unittest.skipUnless(os.name == 'nt' and os.environ.get('MES_LAUNCHER_BUILD_INFO'),
                     'Native launcher contract tests require an explicit existing build-info path.')
class LauncherContractTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        info_path = Path(os.environ['MES_LAUNCHER_BUILD_INFO'])
        cls.info = json.loads(info_path.read_text(encoding='utf-8-sig'))
        cls.launcher = Path(cls.info['executable'])
        cls.temporary = tempfile.TemporaryDirectory(prefix='mes-native-contract-')
        cls.addClassCleanup(cls.temporary.cleanup)
        cls.scratch = Path(cls.temporary.name)
        source = cls.scratch / 'probe.c'
        cls.probe = cls.scratch / 'probe.exe'
        source.write_text(PROBE_SOURCE, encoding='utf-8')
        command = [cls.info['compiler'], '/nologo', '/O1', '/MT', '/W4', '/WX', '/utf-8',
                   '/DUNICODE', '/D_UNICODE', f'/Fo{cls.scratch / "probe.obj"}', f'/Fe{cls.probe}']
        command += ['/I' + path for path in cls.info['includes']]
        command += [str(source), '/link', '/SUBSYSTEM:CONSOLE', '/MACHINE:X64']
        command += ['/LIBPATH:' + path for path in cls.info['libraries']]
        command += ['kernel32.lib']
        compiled = subprocess.run(command, capture_output=True, timeout=30,
                                  creationflags=subprocess.CREATE_NO_WINDOW)
        if compiled.returncode:
            raise AssertionError(compiled.stdout.decode(errors='replace') + compiled.stderr.decode(errors='replace'))

    def setUp(self):
        self.directory = tempfile.TemporaryDirectory(prefix='release-\u03b4-', dir=self.scratch)
        self.addCleanup(self.directory.cleanup)
        self.release = Path(self.directory.name) / 'MES with spaces \u732b'
        (self.release / 'runtime').mkdir(parents=True)
        (self.release / 'app').mkdir()
        self.executable = self.release / 'Moss Engine Synth.exe'
        shutil.copyfile(self.launcher, self.executable)
        shutil.copyfile(self.probe, self.release / 'runtime' / 'python.exe')
        (self.release / 'app' / 'mes.py').write_text('# Native probe never executes Python.\n')
        self.caller = Path(self.directory.name) / 'caller directory'
        self.caller.mkdir()

    def invoke(self, arguments):
        environment = dict(os.environ, TCL_LIBRARY='wrong-tcl', TK_LIBRARY='wrong-tk',
                           OPENBLAS_NUM_THREADS='17', OMP_NUM_THREADS='18', MKL_NUM_THREADS='19')
        return subprocess.run([str(self.executable), *arguments], cwd=self.caller, env=environment,
                              capture_output=True, timeout=10, creationflags=subprocess.CREATE_NO_WINDOW)

    def test_quoted_unicode_empty_and_backslash_arguments_round_trip(self):
        cases = ['', 'two words', '\t', '\\', 'trailing slash\\', 'a"quote', '\\"',
                 'double\\\\"quote', 'C:\\a path\\', '\u03b4\u732b\U0001f331', '--silent']
        randomizer = random.Random(731)
        alphabet = 'abc \\"\t\u03b4\u732b'
        cases += [''.join(randomizer.choice(alphabet) for _ in range(randomizer.randrange(1, 30)))
                  for _ in range(100)]
        result = self.invoke(['--check', *cases])
        self.assertEqual(result.returncode, 37, result.stderr)
        arguments, cwd, environment = read_probe(result.stdout)
        self.assertEqual(arguments[1:4], ['-I', '-B', str(self.release / 'app' / 'mes.py')])
        self.assertEqual(arguments[4:], ['--check', *cases])
        self.assertEqual(Path(cwd), self.caller)
        self.assertEqual(result.stderr, b'probe-stderr')

    def test_local_runtime_environment_and_no_bytecode_flag(self):
        result = self.invoke(['--check'])
        self.assertEqual(result.returncode, 37, result.stderr)
        arguments, cwd, values = read_probe(result.stdout)
        self.assertEqual(Path(arguments[0]), self.release / 'runtime' / 'python.exe')
        self.assertEqual(values, [str(self.release / 'runtime' / 'tcl' / 'tcl8.6'),
                                  str(self.release / 'runtime' / 'tcl' / 'tk8.6'), '1', '1', '1', '1'])
        self.assertEqual(arguments[1:3], ['-I', '-B'])

    def test_headless_export_help_and_silent_check_choose_console_runtime(self):
        for arguments in (['--export-wav', 'out path.wav'], ['--export-midi=out path.mid'],
                          ['--help'], ['-h'], ['--silent', '--check']):
            with self.subTest(arguments=arguments):
                result = self.invoke(arguments)
                self.assertEqual(result.returncode, 37, result.stderr)
                actual, _, _ = read_probe(result.stdout)
                self.assertEqual(actual[4:], arguments)

    def test_missing_runtime_returns_stderr_without_opening_a_window(self):
        (self.release / 'runtime' / 'python.exe').unlink()
        result = self.invoke(['--check'])
        self.assertEqual(result.returncode, 2)
        self.assertIn(b'bundled Python runtime is missing', result.stderr)
        self.assertEqual(result.stdout, b'')

    def test_missing_app_returns_stderr_without_opening_a_window(self):
        (self.release / 'app' / 'mes.py').unlink()
        result = self.invoke(['--check'])
        self.assertEqual(result.returncode, 2)
        self.assertIn(b'app/mes.py entry point is missing', result.stderr)

    def test_binary_is_x64_gui_subsystem_with_icon_version_and_manifest_resources(self):
        data = self.launcher.read_bytes()
        pe = struct.unpack_from('<I', data, 0x3c)[0]
        self.assertEqual(data[pe:pe + 4], b'PE\0\0')
        self.assertEqual(struct.unpack_from('<H', data, pe + 4)[0], 0x8664)
        sections = struct.unpack_from('<H', data, pe + 6)[0]
        optional_size = struct.unpack_from('<H', data, pe + 20)[0]
        optional = pe + 24
        self.assertEqual(struct.unpack_from('<H', data, optional)[0], 0x20b)
        self.assertEqual(struct.unpack_from('<H', data, optional + 68)[0], 2)
        resource_rva = struct.unpack_from('<I', data, optional + 112 + 16)[0]
        resource_offset = None
        for index in range(sections):
            section = optional + optional_size + index * 40
            size, rva, raw_size, raw = struct.unpack_from('<IIII', data, section + 8)
            if rva <= resource_rva < rva + max(size, raw_size):
                resource_offset = raw + resource_rva - rva
                break
        self.assertIsNotNone(resource_offset)
        named, numbered = struct.unpack_from('<HH', data, resource_offset + 12)
        kinds = {struct.unpack_from('<I', data, resource_offset + 16 + index * 8)[0]
                 for index in range(named + numbered)}
        self.assertTrue({3, 14, 16, 24}.issubset(kinds))


if __name__ == '__main__':
    unittest.main()
