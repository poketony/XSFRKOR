# Fixed EXP fonts

These are byte-for-byte snapshots of the approved retail assets.

| File | Bytes | SHA-256 |
| --- | ---: | --- |
| font0.tex | 492096 | 97ff10c24c7d6c2cbc4c879a1298d8d8abf63610ae30457030e26f8178e56a33 |
| font1.tex | 492096 | 6aaf719a9cd972f5a4c0c66999cc31fb2abebe01b72d0623c5b221046bc48c62 |

The full EXP build copies both files unchanged and encodes all editable text
banks with the approved retail 2,350-cell Hangul mapping. Do not use these
textures with text rebuilt using the older additive EXP mapping.

The builder checks original glyph codes in the SB, TXD, field, battle,
movie and executable editor records before switching the map. A Japanese code
that would display as Hangul is reported with its source location. Partial lab
builds retain the additive mapping because they do not rebuild every bank.
No retail workspace or installed font is needed for the full EXP build.
