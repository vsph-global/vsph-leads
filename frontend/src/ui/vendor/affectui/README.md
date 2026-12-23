# Vendored affectUI loaders

These are the user-supplied public MIT versions, copied without changing their
component source (the thinking loader's logical lines are reconstructed with normalized LF
line endings from the supplied text). See the accompanying `LICENSE`.

| File | Public upstream blob | SHA-256 of vendored source |
| --- | --- | --- |
| [ShimmerLoader.tsx](https://github.com/flohoeller/affectui/blob/main/motion/shimmer-loader.tsx) | `74d8121812de66ca3afb59d9ca177b1d71c065b1` | `2e78e807573cdf1f382400fba4c04f1828ebc847562ac8296683f6ac9fd370f3` |
| [ThinkingLoader.tsx](https://github.com/flohoeller/affectui/blob/main/components/thinking-loader-clean.tsx) | `0e965070d27c6e7a659cdbcf44a8460b6716942b` | `2adbb037d99cecd95ca483dc874b70f571812a0bc6d53ee8229a1d9ede36c803` |

Both vendored files' Git blob hashes match the public upstream files exactly. The
supplied ThinkingLoader text was normalized to LF line endings; no component
logic or styles were rewritten. The app mounts these only when the corresponding real
request is pending. ThinkingLoader receives an explicitly controlled single
phase, rather than cycling through its default illustrative stages.

The workspace's strict `style-src 'self'` policy blocks runtime inline style
injection. `loader-static.css` contains the exact CSS templates extracted
from both vendored components and is included in the external Vite stylesheet.
The upstream component files and CSP remain unchanged.
