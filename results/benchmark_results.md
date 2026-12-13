| Method | N | Build (s) | Total (s) | Values/s | Peak memory | Runs | Reference check | Agrees with others |
|---|--:|--:|--:|--:|--:|--:|---|:-:|
| naive | 100 | 0.0000 | 0.0004 | 267,903 | 0.00 MB | 7 | pass vs sqrt (all values) | yes |
| sqrt | 100 | 0.0000 | 0.0001 | 838,722 | 0.00 MB | 7 | pass vs naive (all values) | yes |
| cached | 100 | 0.0000 | 0.0003 | 300,500 | 0.04 MB | 7 | pass vs sqrt (all values) | yes |
| sieve | 100 | 0.0000 | 0.0001 | 1,087,429 | 0.00 MB | 7 | pass vs sqrt (all values) | yes |
| spf | 100 | 0.0000 | 0.0001 | 785,016 | 0.00 MB | 7 | pass vs sqrt (all values) | yes |
| naive | 1,000 | 0.0000 | 0.0296 | 33,768 | 0.02 MB | 7 | pass vs sqrt (all values) | yes |
| sqrt | 1,000 | 0.0000 | 0.0020 | 511,310 | 0.02 MB | 7 | pass vs naive (all values) | yes |
| cached | 1,000 | 0.0000 | 0.0049 | 204,064 | 0.49 MB | 7 | pass vs sqrt (all values) | yes |
| sieve | 1,000 | 0.0008 | 0.0012 | 827,908 | 0.02 MB | 7 | pass vs sqrt (all values) | yes |
| spf | 1,000 | 0.0002 | 0.0014 | 710,949 | 0.02 MB | 7 | pass vs sqrt (all values) | yes |
| naive | 10,000 | 0.0000 | 3.0828 | 3,244 | 0.16 MB | 3 | pass vs sqrt (all values) | yes |
| sqrt | 10,000 | 0.0000 | 0.0433 | 230,982 | 0.16 MB | 7 | pass vs naive (all values) | yes |
| cached | 10,000 | 0.0000 | 0.0994 | 100,653 | 6.16 MB | 7 | pass vs sqrt (all values) | yes |
| sieve | 10,000 | 0.0107 | 0.0153 | 653,671 | 0.24 MB | 7 | pass vs sqrt (all values) | yes |
| spf | 10,000 | 0.0019 | 0.0155 | 645,192 | 0.20 MB | 7 | pass vs sqrt (all values) | yes |
| sqrt | 100,000 | 0.0000 | 1.1988 | 83,419 | 1.57 MB | 5 | pass vs naive (52 sampled) | yes |
| cached | 100,000 | 0.0000 | 2.1096 | 47,402 | 74.86 MB | 3 | pass vs sqrt (all values) | yes |
| sieve | 100,000 | 0.1268 | 0.1716 | 582,755 | 2.38 MB | 7 | pass vs sqrt (all values) | yes |
| spf | 100,000 | 0.0190 | 0.1564 | 639,360 | 1.96 MB | 7 | pass vs sqrt (all values) | yes |
| sqrt | 1,000,000 | 0.0000 | 44.4582 | 22,493 | 15.74 MB | 1 | pass vs naive (52 sampled) | yes |
| cached | 1,000,000 | 0.0000 | 62.7971 | 15,924 | 841.64 MB | 1 | pass vs sqrt (1,002 sampled) | yes |
| sieve | 1,000,000 | 2.5306 | 3.0562 | 327,202 | 23.84 MB | 3 | pass vs sqrt (1,002 sampled) | yes |
| spf | 1,000,000 | 0.2437 | 1.8870 | 529,930 | 19.64 MB | 5 | pass vs sqrt (1,002 sampled) | yes |

Skipped (projected over the 120 s budget): naive from N = 100,000.

Sieve extension overhead, growing to N = 1,000,000 in k equal chunks:

| Construction | Seconds | vs one-shot |
|---|--:|--:|
| one-shot build | 2.538 | 1.00x |
| 1 extension(s) | 2.577 | 1.02x |
| 10 extension(s) | 2.833 | 1.12x |
| 100 extension(s) | 10.008 | 3.94x |

Benchmark completed.
Reference check passed: every result matched an independent implementation, against sqrt trial division: every value up to N=100,000 and a seeded sample of ~1,002 values at N=1,000,000; against the naive search (for the sqrt method): every value up to N=10,000 and a seeded sample of ~52 values at N=100,000, 1,000,000.
All methods that ran agreed with each other at N=100, 1,000, 10,000, 100,000, 1,000,000.

Machine: Python 3.14.4 (CPython) on Linux-7.0.0-48-generic-x86_64-with-glibc2.43.
