# MESI licensing

**Original software: MIT. Pantheon artwork and branding: separate terms.**

## Software and musical material

The [MIT license](LICENSE) applies to MESI's original Python and C/C++ code,
build scripts, tests, tools, software documentation, numeric presets, original
musical patterns, and synthesized reference WAVs. This includes the original DSP
excerpts copied into this repository from Pantheon, as recorded in PROVENANCE.json.
It does not relicense any other part of the Pantheon game or its repository.

You may use, modify and redistribute this software, including commercially,
under MIT's terms. Preserve its copyright and permission notice. No additional
MESI attribution or royalty condition is imposed on the music you make with it.
Rights in material you import or record from other sources remain separate.

## Artwork, characters, icons and product branding

The visual assets under `art/`, including SVG/PNG/ICO icons, are excluded from
the MIT grant. Pantheon and Hughes Virtual character art, logos, product names
and branding are governed by [Pantheon asset and branding terms](PANTHEON-ASSETS.md).
Those terms permit normal use of MESI and free redistribution of unchanged
official builds with notices, but do not grant general asset reuse or branding
rights. An open-source code license does not grant trademark rights.

MIT code forks may replace these assets and public-facing branding with their
own. Factual references to MESI and source-code identifiers are permitted;
do not imply that a fork is an official or endorsed product.

## Loafian Bible

The [Loafian Bible](reference/lore/README.md), including its literary text and
illustrations, is also excluded from MIT and covered by the
[Pantheon terms](PANTHEON-ASSETS.md). It is creative lore, not software
documentation. Publishing it for readers does not make its artwork, characters
or stories open-source assets.

## Third-party components

The 75 stereo WAVs in [Horizons](synth_workshop/horizons/README.md) use
[CC0 1.0](synth_workshop/horizons/CC0-1.0.txt) recordings of an upright
piano, bowed string sections, flute and pipe organ from VS Chamber Orchestra
Community Edition. The [recording manifest](synth_workshop/horizons/source.json)
lists source paths, hashes and preparation details. The native preview embeds
the same set. The original synthesis and processing code remains MIT licensed.

The 35 harp, cello and violin recordings in [the string bank](synth_workshop/samples/README.md) come from VSCO 2 Community Edition under [CC0 1.0](synth_workshop/samples/CC0-1.0.txt). The native preview embeds the same recordings.

Dependencies and any third-party files retain their own licenses and notices.
The portable runtime's inventory is in `THIRD-PARTY-NOTICES.txt`; the source copy
is in `packaging/THIRD-PARTY-NOTICES.txt`. The external Steinberg VST3 SDK is
separately licensed; see `native/vst3/README.md` and the SDK's supplied license.
No third-party code is relicensed by MESI's MIT file.

Provenance files and older release notes are historical records. Statements in
them that licensing was pending describe that earlier state; this document and
the accompanying licenses state the current grants for this release.
