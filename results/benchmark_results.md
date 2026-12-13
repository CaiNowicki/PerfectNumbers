| Method | N | Build (s) | Total (s) | Values/s | Peak memory | Runs | Identical |
|---|--:|--:|--:|--:|--:|--:|:-:|
| naive | 100 | 0.0000 | 0.0004 | 283,835 | 0.00 MB | 7 | yes |
| sqrt | 100 | 0.0000 | 0.0001 | 1,071,708 | 0.00 MB | 7 | yes |
| cached | 100 | 0.0000 | 0.0002 | 410,386 | 0.04 MB | 7 | yes |
| sieve | 100 | 0.0001 | 0.0001 | 1,568,529 | 0.00 MB | 7 | yes |
| spf | 100 | 0.0000 | 0.0001 | 1,076,507 | 0.00 MB | 7 | yes |
| naive | 1,000 | 0.0000 | 0.0309 | 32,351 | 0.02 MB | 7 | yes |
| sqrt | 1,000 | 0.0000 | 0.0019 | 527,382 | 0.02 MB | 7 | yes |
| cached | 1,000 | 0.0000 | 0.0045 | 220,769 | 0.49 MB | 7 | yes |
| sieve | 1,000 | 0.0008 | 0.0010 | 1,036,641 | 0.02 MB | 7 | yes |
| spf | 1,000 | 0.0002 | 0.0010 | 998,294 | 0.02 MB | 7 | yes |
| naive | 10,000 | 0.0000 | 3.5498 | 2,817 | 0.16 MB | 3 | yes |
| sqrt | 10,000 | 0.0000 | 0.0456 | 219,200 | 0.16 MB | 7 | yes |
| cached | 10,000 | 0.0000 | 0.0992 | 100,825 | 6.16 MB | 7 | yes |
| sieve | 10,000 | 0.0104 | 0.0117 | 851,089 | 0.24 MB | 7 | yes |
| spf | 10,000 | 0.0019 | 0.0116 | 862,913 | 0.20 MB | 7 | yes |
| sqrt | 100,000 | 0.0000 | 1.2013 | 83,241 | 1.57 MB | 5 | yes |
| cached | 100,000 | 0.0000 | 2.0437 | 48,931 | 74.86 MB | 3 | yes |
| sieve | 100,000 | 0.1797 | 0.1961 | 509,983 | 2.38 MB | 7 | yes |
| spf | 100,000 | 0.0227 | 0.1401 | 713,590 | 1.96 MB | 7 | yes |
| sqrt | 1,000,000 | 0.0000 | 48.4030 | 20,660 | 15.74 MB | 1 | yes |
| cached | 1,000,000 | 0.0000 | 64.3167 | 15,548 | 841.64 MB | 1 | yes |
| sieve | 1,000,000 | 2.5645 | 2.7172 | 368,031 | 23.84 MB | 3 | yes |
| spf | 1,000,000 | 0.2205 | 1.3698 | 730,034 | 19.64 MB | 5 | yes |

Skipped (projected over the 60 s budget): naive from N = 100,000.

Sieve extension overhead, growing to N = 1,000,000 in k equal chunks:

| Construction | Seconds | vs one-shot |
|---|--:|--:|
| one-shot build | 2.233 | 1.00x |
| 1 extension(s) | 2.363 | 1.06x |
| 10 extension(s) | 2.622 | 1.17x |
| 100 extension(s) | 10.002 | 4.48x |

Machine: Python 3.14.4 (CPython) on Linux-7.0.0-48-generic-x86_64-with-glibc2.43.
