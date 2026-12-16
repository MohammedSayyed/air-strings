## TD frame rate during the live sessions (camera + MediaPipe on)

| session | frames | mean fps | frames slower than 1/55 s | p99 frame | longest frame |
|---|---|---|---|---|---|
| session_01 | 6017 | 54.7 | 7.11% | 50.0 ms | 200 ms |
| session_02_postures | 18029 | 59.2 | 1.00% | 16.7 ms | 200 ms |
| session_02_retest | 16183 | 58.6 | 0.88% | 16.7 ms | 200 ms |

## Adapter time per frame in TD (replays, hands present)

| replay | frames | mean | p99 | max |
|---|---|---|---|---|
| session_01_pass1 | 6047 | 0.804 ms | 1.176 ms | 13.11 ms |
| session_01_pass2 | 6047 | 0.810 ms | 1.288 ms | 10.49 ms |
| session_02_postures_pass1 | 18059 | 0.824 ms | 2.842 ms | 44.32 ms |
| session_02_postures_pass2 | 18059 | 0.853 ms | 3.640 ms | 31.95 ms |
| session_02_retest_pass1 | 16213 | 0.964 ms | 7.853 ms | 137.73 ms |
| session_02_retest_pass2 | 16213 | 0.673 ms | 1.605 ms | 121.65 ms |
