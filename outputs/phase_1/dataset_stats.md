# Dataset statistics

Recording counts, class balances and window counts from the verified CWRU and +6 dB MIMII valve archives.

| Protocol | Split | Recordings | Recordings by class | Windows by class | Native rates by file (Hz) | Raw duration (s) | Windowed duration (s) |
|---|---|---:|---|---|---|---:|---:|
| CWRU standard | train | 20 | ball 6, inner_race 6, normal 2, outer_race 6 | ball 60, inner_race 60, normal 20, outer_race 60 | 12000 18, 48000 2 | 203.02 | 200.00 |
| CWRU standard | validation | 10 | ball 3, inner_race 3, normal 1, outer_race 3 | ball 30, inner_race 30, normal 10, outer_race 30 | 12000 9, 48000 1 | 101.70 | 100.00 |
| CWRU standard | test | 10 | ball 3, inner_race 3, normal 1, outer_race 3 | ball 30, inner_race 30, normal 5, outer_race 30 | 12000 9, 48000 1 | 96.58 | 95.00 |
| CWRU leave-one-load-out, test 0 HP | train | 20 | ball 6, inner_race 6, normal 2, outer_race 6 | ball 60, inner_race 60, normal 20, outer_race 60 | 12000 18, 48000 2 | 203.02 | 200.00 |
| CWRU leave-one-load-out, test 0 HP | validation | 10 | ball 3, inner_race 3, normal 1, outer_race 3 | ball 30, inner_race 30, normal 10, outer_race 30 | 12000 9, 48000 1 | 101.70 | 100.00 |
| CWRU leave-one-load-out, test 0 HP | test | 10 | ball 3, inner_race 3, normal 1, outer_race 3 | ball 30, inner_race 30, normal 5, outer_race 30 | 12000 9, 48000 1 | 96.58 | 95.00 |
| CWRU leave-one-load-out, test 1 HP | train | 20 | ball 6, inner_race 6, normal 2, outer_race 6 | ball 60, inner_race 60, normal 20, outer_race 60 | 12000 18, 48000 2 | 203.20 | 200.00 |
| CWRU leave-one-load-out, test 1 HP | validation | 10 | ball 3, inner_race 3, normal 1, outer_race 3 | ball 30, inner_race 30, normal 5, outer_race 30 | 12000 9, 48000 1 | 96.58 | 95.00 |
| CWRU leave-one-load-out, test 1 HP | test | 10 | ball 3, inner_race 3, normal 1, outer_race 3 | ball 30, inner_race 30, normal 10, outer_race 30 | 12000 9, 48000 1 | 101.51 | 100.00 |
| CWRU leave-one-load-out, test 2 HP | train | 20 | ball 6, inner_race 6, normal 2, outer_race 6 | ball 60, inner_race 60, normal 20, outer_race 60 | 12000 18, 48000 2 | 203.21 | 200.00 |
| CWRU leave-one-load-out, test 2 HP | validation | 10 | ball 3, inner_race 3, normal 1, outer_race 3 | ball 30, inner_race 30, normal 5, outer_race 30 | 12000 9, 48000 1 | 96.58 | 95.00 |
| CWRU leave-one-load-out, test 2 HP | test | 10 | ball 3, inner_race 3, normal 1, outer_race 3 | ball 30, inner_race 30, normal 10, outer_race 30 | 12000 9, 48000 1 | 101.50 | 100.00 |
| CWRU leave-one-load-out, test 3 HP | train | 20 | ball 6, inner_race 6, normal 2, outer_race 6 | ball 60, inner_race 60, normal 20, outer_race 60 | 12000 18, 48000 2 | 203.02 | 200.00 |
| CWRU leave-one-load-out, test 3 HP | validation | 10 | ball 3, inner_race 3, normal 1, outer_race 3 | ball 30, inner_race 30, normal 5, outer_race 30 | 12000 9, 48000 1 | 96.58 | 95.00 |
| CWRU leave-one-load-out, test 3 HP | test | 10 | ball 3, inner_race 3, normal 1, outer_race 3 | ball 30, inner_race 30, normal 10, outer_race 30 | 12000 9, 48000 1 | 101.70 | 100.00 |
| CWRU 0.021-inch holdout | train | 14 | ball 4, inner_race 4, normal 2, outer_race 4 | ball 40, inner_race 40, normal 20, outer_race 40 | 12000 12, 48000 2 | 142.06 | 140.00 |
| CWRU 0.021-inch holdout | validation | 7 | ball 2, inner_race 2, normal 1, outer_race 2 | ball 20, inner_race 20, normal 5, outer_race 20 | 12000 6, 48000 1 | 66.03 | 65.00 |
| CWRU 0.021-inch holdout | test | 4 | ball 1, inner_race 1, normal 1, outer_race 1 | ball 10, inner_race 10, normal 10, outer_race 10 | 12000 3, 48000 1 | 40.63 | 40.00 |
| MIMII per-ID | train | 2,582 | normal 2,582 | normal 2,582 | 16000 2,582 | 25,820.00 | 25,820.00 |
| MIMII per-ID | test | 1,588 | abnormal 479, normal 1,109 | abnormal 479, normal 1,109 | 16000 1,588 | 15,880.00 | 15,880.00 |
| MIMII per-ID, id_00 | train | 693 | normal 693 | normal 693 | 16000 693 | 6,930.00 | 6,930.00 |
| MIMII per-ID, id_00 | test | 417 | abnormal 119, normal 298 | abnormal 119, normal 298 | 16000 417 | 4,170.00 | 4,170.00 |
| MIMII per-ID, id_02 | train | 495 | normal 495 | normal 495 | 16000 495 | 4,950.00 | 4,950.00 |
| MIMII per-ID, id_02 | test | 333 | abnormal 120, normal 213 | abnormal 120, normal 213 | 16000 333 | 3,330.00 | 3,330.00 |
| MIMII per-ID, id_04 | train | 700 | normal 700 | normal 700 | 16000 700 | 7,000.00 | 7,000.00 |
| MIMII per-ID, id_04 | test | 420 | abnormal 120, normal 300 | abnormal 120, normal 300 | 16000 420 | 4,200.00 | 4,200.00 |
| MIMII per-ID, id_06 | train | 694 | normal 694 | normal 694 | 16000 694 | 6,940.00 | 6,940.00 |
| MIMII per-ID, id_06 | test | 418 | abnormal 120, normal 298 | abnormal 120, normal 298 | 16000 418 | 4,180.00 | 4,180.00 |
| MIMII cross-ID | train | 1,948 | abnormal 240, normal 1,708 | abnormal 240, normal 1,708 | 16000 1,948 | 19,480.00 | 19,480.00 |
| MIMII cross-ID | validation | 1,112 | abnormal 120, normal 992 | abnormal 120, normal 992 | 16000 1,112 | 11,120.00 | 11,120.00 |
| MIMII cross-ID | test | 1,110 | abnormal 119, normal 991 | abnormal 119, normal 991 | 16000 1,110 | 11,100.00 | 11,100.00 |
