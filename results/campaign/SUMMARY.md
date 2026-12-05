# Campaign summary (auto-generated from runs.csv / services.csv)

All numbers come from simulation runs with the assumptions in config/*.yaml; not vehicle measurements.

## Per fault and strategy

| fault     | strategy      |   runs |   affected_svc_per_run |   detection_median_s |   p0_int_median_s |   p0_int_p95_s |   p1_int_median_s |   p1_int_p95_s |   recovery_success_pct |   n_affected_svc |   uncontrolled_interruption_pct |   cont_ci_lo |   cont_ci_hi |   full_or_degraded_pct |   dmr_p0p1_pct |   degraded_s |   policy_s |   migrations |   false_failovers |
|:----------|:--------------|-------:|-----------------------:|---------------------:|------------------:|---------------:|------------------:|---------------:|-----------------------:|-----------------:|--------------------------------:|-------------:|-------------:|-----------------------:|---------------:|-------------:|-----------:|-------------:|------------------:|
| SVC-CRASH | none          |     30 |                  1     |              nan     |            60.055 |         60.866 |             0     |          0     |                  0     |               30 |                          99.983 |        0     |        0     |                  0.017 |         12.498 |        0     |      0     |        0     |                 0 |
| SVC-CRASH | conventional  |     30 |                  1     |                0.035 |             0.06  |          0.07  |             0     |          0     |                100     |               30 |                           0.105 |        0.999 |        0.999 |                 99.895 |          0.013 |        0     |      0     |        1     |                 0 |
| SVC-CRASH | proposed      |     30 |                  1     |                0.035 |             0.06  |          0.07  |             0     |          0     |                100     |               30 |                           0.138 |        0.999 |        0.999 |                 99.862 |          0.017 |        0     |      0     |        2     |                 0 |
| SVC-CRASH | proposed_pred |     30 |                  1     |                0.035 |             0.06  |          0.07  |             0     |          0     |                100     |               30 |                           0.138 |        0.999 |        0.999 |                 99.862 |          0.017 |        0     |      0     |        2     |                 0 |
| SVC-HANG  | none          |     30 |                  1     |              nan     |             0     |          0     |            60.055 |         60.866 |                  0     |               30 |                          99.983 |        0     |        0     |                  0.017 |         12.498 |        0     |      0     |        0     |                 0 |
| SVC-HANG  | conventional  |     30 |                  1     |                0.349 |             0     |          0     |             0.965 |          1.218 |                  0     |               30 |                           1.65  |        0.983 |        0.984 |                 98.35  |          0.206 |        0     |      0     |        0     |                 0 |
| SVC-HANG  | proposed      |     30 |                  1     |                0.105 |             0     |          0     |             0.405 |          0.461 |                100     |               30 |                           0.675 |        0.993 |        0.993 |                 99.325 |          0.084 |        0     |      0     |        0     |                 0 |
| SVC-HANG  | proposed_pred |     30 |                  1     |                0.105 |             0     |          0     |             0.405 |          0.461 |                100     |               30 |                           0.675 |        0.993 |        0.993 |                 99.325 |          0.084 |        0     |      0     |        0     |                 0 |
| CPU-OVL   | none          |     30 |                  4     |              nan     |             0     |          4.665 |             0     |          4.665 |                 27.778 |               36 |                           5.961 |        0.919 |        0.961 |                 94.039 |          2.165 |        0     |      0     |        0     |                 0 |
| CPU-OVL   | conventional  |     30 |                  4     |              nan     |             2.8   |         18.1   |             2.8   |         18.1   |                 19.444 |               36 |                          10.065 |        0.844 |        0.937 |                 89.935 |          3.829 |        0     |      0     |        0     |                 0 |
| CPU-OVL   | proposed      |     30 |                  4     |                2.528 |             0.03  |          0.655 |             0.5   |          4.81  |                 44.444 |               36 |                           3.712 |        0.952 |        0.973 |                 90.356 |          1.352 |        0     |     13.353 |        2     |                 0 |
| CPU-OVL   | proposed_pred |     30 |                  4     |                2.528 |             0.03  |          0.6   |             0.5   |          4.81  |                 44.444 |               36 |                           3.694 |        0.953 |        0.973 |                 90.374 |          1.329 |        0     |     13.353 |        2     |                 0 |
| MEM-PRS   | none          |     30 |                  2.333 |              nan     |             0     |          0.1   |             0     |          0.1   |                 57.143 |               42 |                          64.483 |        0.195 |        0.516 |                 35.517 |          1.986 |        0     |      0     |        0     |                 0 |
| MEM-PRS   | conventional  |     30 |                  2.333 |                2.077 |             0.3   |          0.4   |             0.3   |          1.33  |                 80.952 |               42 |                          21.302 |        0.746 |        0.828 |                 78.698 |          3.761 |        0     |      0     |        0.267 |                 0 |
| MEM-PRS   | proposed      |     30 |                  2.333 |                1.982 |             0.1   |          0.1   |             0.1   |          0.46  |                100     |               42 |                           0.9   |        0.989 |        0.993 |                 79.061 |          1.871 |        0     |     13.202 |        2     |                 0 |
| MEM-PRS   | proposed_pred |     30 |                  2.333 |                1.982 |             0.1   |          0.1   |             0.1   |          0.46  |                100     |               42 |                           0.9   |        0.989 |        0.993 |                 79.061 |          1.871 |        0     |     13.202 |        2     |                 0 |
| NET-DLY   | none          |     30 |                  2     |              nan     |            20     |         20     |            20     |         20     |                  0     |               60 |                          33.321 |        0.666 |        0.668 |                 66.679 |          6.916 |        0     |      0     |        0     |                 0 |
| NET-DLY   | conventional  |     30 |                  2     |              nan     |            20     |         20     |            20     |         20     |                  0     |               60 |                          33.321 |        0.666 |        0.668 |                 66.679 |          6.916 |        0     |      0     |        0     |                 0 |
| NET-DLY   | proposed      |     30 |                  2     |                0.949 |             0.9   |          0.9   |             0.9   |          0.9   |                  0     |               60 |                           1.499 |        0.985 |        0.985 |                 98.501 |          0.346 |       44     |      0     |        0     |                 0 |
| NET-DLY   | proposed_pred |     30 |                  2     |                0.949 |             0.9   |          0.9   |             0.9   |          0.9   |                  0     |               60 |                           1.499 |        0.985 |        0.985 |                 98.501 |          0.346 |       44     |      0     |        0     |                 0 |
| NET-LOSS  | none          |     30 |                nan     |              nan     |             0     |          0     |             0     |          0     |                nan     |                0 |                         nan     |      nan     |      nan     |                nan     |          0.417 |        0     |      0     |        0     |                 0 |
| NET-LOSS  | conventional  |     30 |                nan     |              nan     |             0     |          0     |             0     |          0     |                nan     |                0 |                         nan     |      nan     |      nan     |                nan     |          0.417 |        0     |      0     |        0     |                 0 |
| NET-LOSS  | proposed      |     30 |                nan     |                0.949 |             0     |          0     |             0     |          0     |                nan     |                0 |                         nan     |      nan     |      nan     |                nan     |          0.417 |        0     |      0     |        0     |                 0 |
| NET-LOSS  | proposed_pred |     30 |                nan     |                0.949 |             0     |          0     |             0     |          0     |                nan     |                0 |                         nan     |      nan     |      nan     |                nan     |          0.417 |        0     |      0     |        0     |                 0 |
| LINK-DOWN | none          |     30 |                  4     |              nan     |            20     |         20     |            20     |         20     |                 18.333 |              120 |                          33.321 |        0.666 |        0.668 |                 66.679 |          8.33  |        0     |      0     |        0     |                 0 |
| LINK-DOWN | conventional  |     30 |                  4     |                0.249 |             0.295 |          0.34  |            20     |         20     |                 18.333 |              120 |                          25.115 |        0.748 |        0.75  |                 74.885 |          4.227 |        0     |      0     |        3.267 |                 4 |
| LINK-DOWN | proposed      |     30 |                  4     |                0.249 |             0.29  |          0.34  |             0.29  |          0.34  |                 75     |              120 |                           6.514 |        0.924 |        0.948 |                 93.486 |          0.124 |      195.081 |      0     |        0     |                 0 |
| LINK-DOWN | proposed_pred |     30 |                  4     |                0.249 |             0.29  |          0.34  |             0.29  |          0.34  |                 75     |              120 |                           6.514 |        0.924 |        0.949 |                 93.486 |          0.124 |      195.081 |      0     |        0     |                 0 |
| CTRL-FAIL | none          |     30 |                  4     |              nan     |            60.055 |         60.866 |            60.055 |         60.866 |                  0     |              120 |                          99.983 |        0     |        0     |                  0.017 |         24.996 |        0     |      0     |        0     |                 0 |
| CTRL-FAIL | conventional  |     30 |                  4     |                0.035 |             0.06  |          0.07  |            60.055 |         60.866 |                 25     |              120 |                          75.014 |        0.25  |        0.25  |                 24.986 |         12.511 |        0     |      0     |        3.267 |                 0 |
| CTRL-FAIL | proposed      |     30 |                  4     |                0.035 |             0.06  |          0.07  |             0.345 |          0.39  |                 81.667 |              120 |                          18.688 |        0.78  |        0.855 |                 81.312 |          0.086 |      135.241 |      0     |        1     |                 0 |
| CTRL-FAIL | proposed_pred |     30 |                  4     |                0.035 |             0.06  |          0.07  |             0.345 |          0.39  |                 81.667 |              120 |                          18.688 |        0.78  |        0.855 |                 81.312 |          0.086 |      135.241 |      0     |        1     |                 0 |
| CTRL-PRE  | none          |     30 |                  4     |              nan     |            35.055 |         35.866 |            35.055 |         35.866 |                  0     |              120 |                          58.333 |        0.415 |        0.418 |                 41.667 |         14.583 |        0     |      0     |        0     |                 0 |
| CTRL-PRE  | conventional  |     30 |                  4     |               25.035 |             0.06  |          0.07  |            35.055 |         35.866 |                 25     |              120 |                          43.775 |        0.561 |        0.563 |                 56.225 |          7.304 |        0     |      0     |        3.267 |                 0 |
| CTRL-PRE  | proposed      |     30 |                  4     |               25.035 |             0.06  |          0.07  |             0.34  |          0.39  |                 81.667 |              120 |                          11.049 |        0.87  |        0.913 |                 88.951 |          0.085 |       78.583 |      0     |        1     |                 0 |
| CTRL-PRE  | proposed_pred |     30 |                  4     |               18.642 |             0.03  |          0.03  |             0.14  |          0.19  |                 81.667 |              120 |                          10.845 |        0.872 |        0.916 |                 89.155 |          0.036 |       79.037 |      0     |        1     |                 0 |
| PWR-INT   | none          |     30 |                  8     |              nan     |            25.78  |         26.372 |            25.85  |         26.492 |                 19.167 |              240 |                          42.578 |        0.572 |        0.577 |                 57.422 |         21.293 |        0     |      0     |        0     |                 0 |
| PWR-INT   | conventional  |     30 |                  8     |                0.035 |             0.06  |          0.07  |            25.2   |         25.76  |                 44.167 |              240 |                          31.397 |        0.684 |        0.688 |                 68.603 |         10.417 |        0     |      0     |        6.467 |                 0 |
| PWR-INT   | proposed      |     30 |                  8     |                0.035 |             0.06  |          0.07  |             0.345 |          0.39  |                100     |              240 |                           8.545 |        0.906 |        0.924 |                 91.455 |          0.192 |      165.716 |      0     |        8.467 |                 0 |
| PWR-INT   | proposed_pred |     30 |                  8     |                0.035 |             0.06  |          0.07  |             0.345 |          0.39  |                100     |              240 |                           8.545 |        0.906 |        0.923 |                 91.455 |          0.192 |      165.716 |      0     |        8.5   |                 0 |
| IO-LOSS   | none          |     30 |                  1     |              nan     |            60.055 |         60.866 |             0     |          0     |                  0     |               30 |                          99.983 |        0     |        0     |                  0.017 |         12.498 |        0     |      0     |        0     |                 0 |
| IO-LOSS   | conventional  |     30 |                  1     |              nan     |            60.055 |         60.866 |             0     |          0     |                  0     |               30 |                          99.983 |        0     |        0     |                  0.017 |         12.498 |        0     |      0     |        0     |                 0 |
| IO-LOSS   | proposed      |     30 |                  1     |                0.349 |             0.395 |          0.44  |             0     |          0     |                  0     |               30 |                           0.663 |        0.993 |        0.994 |                 99.337 |          0.083 |       59.621 |      0     |        0     |                 0 |
| IO-LOSS   | proposed_pred |     30 |                  1     |                0.349 |             0.395 |          0.44  |             0     |          0     |                  0     |               30 |                           0.663 |        0.993 |        0.994 |                 99.337 |          0.083 |       59.621 |      0     |        0     |                 0 |
| PHYS-DMG  | none          |     30 |                  4     |              nan     |            60.055 |         60.866 |            60.055 |         60.866 |                  0     |              120 |                          99.983 |        0     |        0     |                  0.017 |         24.996 |        0     |      0     |        0     |                 0 |
| PHYS-DMG  | conventional  |     30 |                  4     |                0.035 |             0.06  |          0.07  |            60.055 |         60.866 |                 25     |              120 |                          75.014 |        0.25  |        0.25  |                 24.986 |         12.511 |        0     |      0     |        3.267 |                 0 |
| PHYS-DMG  | proposed      |     30 |                  4     |                0.035 |             0.06  |          0.07  |             0.345 |          0.39  |                 81.667 |              120 |                          18.688 |        0.772 |        0.855 |                 81.312 |          0.086 |      135.241 |      0     |        1     |                 0 |
| PHYS-DMG  | proposed_pred |     30 |                  4     |                0.035 |             0.06  |          0.07  |             0.345 |          0.39  |                 81.667 |              120 |                          18.688 |        0.772 |        0.855 |                 81.312 |          0.086 |      135.241 |      0     |        1     |                 0 |
| FREE      | none          |     30 |                nan     |              nan     |             0     |          0     |             0     |          0     |                nan     |                0 |                         nan     |      nan     |      nan     |                nan     |          0     |        0     |      0     |        0     |                 0 |
| FREE      | conventional  |     30 |                nan     |              nan     |             0     |          0     |             0     |          0     |                nan     |                0 |                         nan     |      nan     |      nan     |                nan     |          0     |        0     |      0     |        0     |                 0 |
| FREE      | proposed      |     30 |                nan     |              nan     |             0     |          0     |             0     |          0     |                nan     |                0 |                         nan     |      nan     |      nan     |                nan     |          0     |        0     |      0     |        0     |                 0 |
| FREE      | proposed_pred |     30 |                nan     |              nan     |             0     |          0     |             0     |          0     |                nan     |                0 |                         nan     |      nan     |      nan     |                nan     |          0     |        0     |      0     |        0     |                 0 |

## Paired tests (Holm-adjusted over all tests)

| fault     | comparison                | metric            |   n_pairs |   mean_a |   mean_b |   mean_diff |   diff_ci_lo |   diff_ci_hi |   wilcoxon_p |   rank_biserial |   p_holm |
|:----------|:--------------------------|:------------------|----------:|---------:|---------:|------------:|-------------:|-------------:|-------------:|----------------:|---------:|
| SVC-CRASH | conventional vs none      | cont              |        30 |   0.999  |   0.0002 |      0.9988 |       0.9988 |       0.9988 |       0      |          1      |   0.0002 |
| SVC-CRASH | conventional vs none      | p0_interruption_s |        30 |   0.063  |  60.019  |    -59.956  |     -60.1654 |     -59.742  |       0      |         -1      |   0.0002 |
| SVC-CRASH | conventional vs none      | p1_interruption_s |        30 |   0      |   0      |      0      |       0      |       0      |       1      |          0      |   1      |
| SVC-CRASH | conventional vs none      | dmr_p0p1          |        30 |   0.0001 |   0.125  |     -0.1248 |      -0.1249 |      -0.1248 |       0      |         -1      |   0.0002 |
| SVC-CRASH | proposed vs conventional  | cont              |        30 |   0.9986 |   0.999  |     -0.0003 |      -0.0003 |      -0.0003 |       0      |         -1      |   0.0002 |
| SVC-CRASH | proposed vs conventional  | p0_interruption_s |        30 |   0.063  |   0.063  |      0      |       0      |       0      |       1      |          0      |   1      |
| SVC-CRASH | proposed vs conventional  | p1_interruption_s |        30 |   0      |   0      |      0      |       0      |       0      |       1      |          0      |   1      |
| SVC-CRASH | proposed vs conventional  | dmr_p0p1          |        30 |   0.0002 |   0.0001 |      0      |       0      |       0      |       0      |          1      |   0.0002 |
| SVC-CRASH | proposed_pred vs proposed | cont              |        30 |   0.9986 |   0.9986 |      0      |       0      |       0      |       1      |          0      |   1      |
| SVC-CRASH | proposed_pred vs proposed | p0_interruption_s |        30 |   0.063  |   0.063  |      0      |       0      |       0      |       1      |          0      |   1      |
| SVC-CRASH | proposed_pred vs proposed | p1_interruption_s |        30 |   0      |   0      |      0      |       0      |       0      |       1      |          0      |   1      |
| SVC-CRASH | proposed_pred vs proposed | dmr_p0p1          |        30 |   0.0002 |   0.0002 |      0      |       0      |       0      |       1      |          0      |   1      |
| SVC-HANG  | conventional vs none      | cont              |        30 |   0.9835 |   0.0002 |      0.9833 |       0.9825 |       0.9841 |       0      |          1      |   0      |
| SVC-HANG  | conventional vs none      | p0_interruption_s |        30 |   0      |   0      |      0      |       0      |       0      |       1      |          0      |   1      |
| SVC-HANG  | conventional vs none      | p1_interruption_s |        30 |   0.9903 |  60.019  |    -59.0287 |     -59.2393 |     -58.8193 |       0      |         -1      |   0      |
| SVC-HANG  | conventional vs none      | dmr_p0p1          |        30 |   0.0021 |   0.125  |     -0.1229 |      -0.123  |      -0.1228 |       0      |         -1      |   0      |
| SVC-HANG  | proposed vs conventional  | cont              |        30 |   0.9933 |   0.9835 |      0.0097 |       0.009  |       0.0105 |       0      |          1      |   0      |
| SVC-HANG  | proposed vs conventional  | p0_interruption_s |        30 |   0      |   0      |      0      |       0      |       0      |       1      |          0      |   1      |
| SVC-HANG  | proposed vs conventional  | p1_interruption_s |        30 |   0.405  |   0.9903 |     -0.5853 |      -0.6337 |      -0.54   |       0      |         -1      |   0.0002 |
| SVC-HANG  | proposed vs conventional  | dmr_p0p1          |        30 |   0.0008 |   0.0021 |     -0.0012 |      -0.0013 |      -0.0011 |       0      |         -1      |   0.0002 |
| SVC-HANG  | proposed_pred vs proposed | cont              |        30 |   0.9933 |   0.9933 |      0      |       0      |       0      |       1      |          0      |   1      |
| SVC-HANG  | proposed_pred vs proposed | p0_interruption_s |        30 |   0      |   0      |      0      |       0      |       0      |       1      |          0      |   1      |
| SVC-HANG  | proposed_pred vs proposed | p1_interruption_s |        30 |   0.405  |   0.405  |      0      |       0      |       0      |       1      |          0      |   1      |
| SVC-HANG  | proposed_pred vs proposed | dmr_p0p1          |        30 |   0.0008 |   0.0008 |      0      |       0      |       0      |       1      |          0      |   1      |
| CPU-OVL   | conventional vs none      | cont              |         9 |   0.8993 |   0.9404 |     -0.041  |      -0.1056 |      -0.008  |       0.0039 |         -1      |   0.3281 |
| CPU-OVL   | conventional vs none      | p0_interruption_s |        30 |   6.01   |   1.0533 |      4.9567 |       2.06   |       7.95   |       0.0004 |          1      |   0.0332 |
| CPU-OVL   | conventional vs none      | p1_interruption_s |        30 |   6.01   |   1.0533 |      4.9567 |       2.49   |       7.9434 |       0.0004 |          1      |   0.0332 |
| CPU-OVL   | conventional vs none      | dmr_p0p1          |        30 |   0.0383 |   0.0217 |      0.0166 |       0.0162 |       0.017  |       0      |          1      |   0      |
| CPU-OVL   | proposed vs conventional  | cont              |         9 |   0.9629 |   0.8993 |      0.0635 |       0.0266 |       0.1252 |       0.0039 |          1      |   0.3281 |
| CPU-OVL   | proposed vs conventional  | p0_interruption_s |        30 |   0.213  |   6.01   |     -5.797  |      -8.5213 |      -3.2432 |       0.0085 |         -0.5484 |   0.6962 |
| CPU-OVL   | proposed vs conventional  | p1_interruption_s |        30 |   1.25   |   6.01   |     -4.76   |      -7.6567 |      -2.3401 |       0.0008 |         -0.9833 |   0.0639 |
| CPU-OVL   | proposed vs conventional  | dmr_p0p1          |        30 |   0.0135 |   0.0383 |     -0.0248 |      -0.0276 |      -0.022  |       0      |         -1      |   0      |
| CPU-OVL   | proposed_pred vs proposed | cont              |         9 |   0.9631 |   0.9629 |      0.0002 |       0      |       0.0005 |       1      |          1      |   1      |
| CPU-OVL   | proposed_pred vs proposed | p0_interruption_s |        30 |   0.2    |   0.213  |     -0.013  |      -0.039  |       0      |       0.3173 |         -1      |   1      |
| CPU-OVL   | proposed_pred vs proposed | p1_interruption_s |        30 |   1.25   |   1.25   |      0      |       0      |       0      |       1      |          0      |   1      |
| CPU-OVL   | proposed_pred vs proposed | dmr_p0p1          |        30 |   0.0133 |   0.0135 |     -0.0002 |      -0.0007 |       0      |       0.3173 |         -1      |   1      |
| MEM-PRS   | conventional vs none      | cont              |        18 |   0.787  |   0.3552 |      0.4318 |       0.3119 |       0.552  |       0      |          1      |   0.0007 |
| MEM-PRS   | conventional vs none      | p0_interruption_s |        30 |   0.2667 |   0.0267 |      0.24   |       0.2033 |       0.2767 |       0      |          1      |   0.0002 |
| MEM-PRS   | conventional vs none      | p1_interruption_s |        30 |   0.5703 |   0.0267 |      0.5437 |       0.4023 |       0.7027 |       0      |          1      |   0.0002 |
| MEM-PRS   | conventional vs none      | dmr_p0p1          |        30 |   0.0376 |   0.0199 |      0.0178 |       0.0147 |       0.0208 |       0      |          1      |   0      |
| MEM-PRS   | proposed vs conventional  | cont              |        18 |   0.991  |   0.787  |      0.204  |       0.1639 |       0.2436 |       0      |          1      |   0.0007 |
| MEM-PRS   | proposed vs conventional  | p0_interruption_s |        30 |   0.1    |   0.2667 |     -0.1667 |      -0.2033 |      -0.1267 |       0      |         -1      |   0.0014 |
| MEM-PRS   | proposed vs conventional  | p1_interruption_s |        30 |   0.196  |   0.5703 |     -0.3743 |      -0.4687 |      -0.2887 |       0      |         -1      |   0.0001 |
| MEM-PRS   | proposed vs conventional  | dmr_p0p1          |        30 |   0.0187 |   0.0376 |     -0.0189 |      -0.0211 |      -0.0165 |       0      |         -1      |   0      |
| MEM-PRS   | proposed_pred vs proposed | cont              |        18 |   0.991  |   0.991  |      0      |       0      |       0      |       1      |          0      |   1      |
| MEM-PRS   | proposed_pred vs proposed | p0_interruption_s |        30 |   0.1    |   0.1    |      0      |       0      |       0      |       1      |          0      |   1      |
| MEM-PRS   | proposed_pred vs proposed | p1_interruption_s |        30 |   0.196  |   0.196  |      0      |       0      |       0      |       1      |          0      |   1      |
| MEM-PRS   | proposed_pred vs proposed | dmr_p0p1          |        30 |   0.0187 |   0.0187 |      0      |       0      |       0      |       1      |          0      |   1      |
| NET-DLY   | conventional vs none      | cont              |        30 |   0.6668 |   0.6668 |      0      |       0      |       0      |       1      |          0      |   1      |
| NET-DLY   | conventional vs none      | p0_interruption_s |        30 |  20      |  20      |      0      |       0      |       0      |       1      |          0      |   1      |
| NET-DLY   | conventional vs none      | p1_interruption_s |        30 |  20      |  20      |      0      |       0      |       0      |       1      |          0      |   1      |
| NET-DLY   | conventional vs none      | dmr_p0p1          |        30 |   0.0692 |   0.0692 |      0      |       0      |       0      |       1      |          0      |   1      |
| NET-DLY   | proposed vs conventional  | cont              |        30 |   0.985  |   0.6668 |      0.3182 |       0.3171 |       0.3193 |       0      |          1      |   0.0002 |
| NET-DLY   | proposed vs conventional  | p0_interruption_s |        30 |   0.9    |  20      |    -19.1    |     -19.1    |     -19.1    |       0      |         -1      |   0      |
| NET-DLY   | proposed vs conventional  | p1_interruption_s |        30 |   0.9    |  20      |    -19.1    |     -19.1    |     -19.1    |       0      |         -1      |   0      |
| NET-DLY   | proposed vs conventional  | dmr_p0p1          |        30 |   0.0035 |   0.0692 |     -0.0657 |      -0.0659 |      -0.0655 |       0      |         -1      |   0.0002 |
| NET-DLY   | proposed_pred vs proposed | cont              |        30 |   0.985  |   0.985  |      0      |       0      |       0      |       1      |          0      |   1      |
| NET-DLY   | proposed_pred vs proposed | p0_interruption_s |        30 |   0.9    |   0.9    |      0      |       0      |       0      |       1      |          0      |   1      |
| NET-DLY   | proposed_pred vs proposed | p1_interruption_s |        30 |   0.9    |   0.9    |      0      |       0      |       0      |       1      |          0      |   1      |
| NET-DLY   | proposed_pred vs proposed | dmr_p0p1          |        30 |   0.0035 |   0.0035 |      0      |       0      |       0      |       1      |          0      |   1      |
| NET-LOSS  | conventional vs none      | p0_interruption_s |        30 |   0      |   0      |      0      |       0      |       0      |       1      |          0      |   1      |
| NET-LOSS  | conventional vs none      | p1_interruption_s |        30 |   0      |   0      |      0      |       0      |       0      |       1      |          0      |   1      |
| NET-LOSS  | conventional vs none      | dmr_p0p1          |        30 |   0.0042 |   0.0042 |      0      |       0      |       0      |       1      |          0      |   1      |
| NET-LOSS  | proposed vs conventional  | p0_interruption_s |        30 |   0      |   0      |      0      |       0      |       0      |       1      |          0      |   1      |
| NET-LOSS  | proposed vs conventional  | p1_interruption_s |        30 |   0      |   0      |      0      |       0      |       0      |       1      |          0      |   1      |
| NET-LOSS  | proposed vs conventional  | dmr_p0p1          |        30 |   0.0042 |   0.0042 |      0      |       0      |       0      |       1      |          0      |   1      |
| NET-LOSS  | proposed_pred vs proposed | p0_interruption_s |        30 |   0      |   0      |      0      |       0      |       0      |       1      |          0      |   1      |
| NET-LOSS  | proposed_pred vs proposed | p1_interruption_s |        30 |   0      |   0      |      0      |       0      |       0      |       1      |          0      |   1      |
| NET-LOSS  | proposed_pred vs proposed | dmr_p0p1          |        30 |   0.0042 |   0.0042 |      0      |       0      |       0      |       1      |          0      |   1      |
| LINK-DOWN | conventional vs none      | cont              |        30 |   0.7488 |   0.6668 |      0.0821 |       0.0817 |       0.0824 |       0      |          1      |   0.0002 |
| LINK-DOWN | conventional vs none      | p0_interruption_s |        30 |   0.2997 |  20      |    -19.7003 |     -19.71   |     -19.6907 |       0      |         -1      |   0.0002 |
| LINK-DOWN | conventional vs none      | p1_interruption_s |        30 |  20      |  20      |      0      |       0      |       0      |       1      |          0      |   1      |
| LINK-DOWN | conventional vs none      | dmr_p0p1          |        30 |   0.0423 |   0.0833 |     -0.041  |      -0.0412 |      -0.0409 |       0      |         -1      |   0.0002 |
| LINK-DOWN | proposed vs conventional  | cont              |        30 |   0.9349 |   0.7488 |      0.186  |       0.1747 |       0.1995 |       0      |          1      |   0      |
| LINK-DOWN | proposed vs conventional  | p0_interruption_s |        30 |   0.2973 |   0.2997 |     -0.0023 |      -0.004  |      -0.001  |       0.0152 |         -1      |   1      |
| LINK-DOWN | proposed vs conventional  | p1_interruption_s |        30 |   0.2973 |  20      |    -19.7027 |     -19.7127 |     -19.6927 |       0      |         -1      |   0.0002 |
| LINK-DOWN | proposed vs conventional  | dmr_p0p1          |        30 |   0.0012 |   0.0423 |     -0.041  |      -0.0412 |      -0.0409 |       0      |         -1      |   0.0002 |
| LINK-DOWN | proposed_pred vs proposed | cont              |        30 |   0.9349 |   0.9349 |      0      |       0      |       0      |       1      |          0      |   1      |
| LINK-DOWN | proposed_pred vs proposed | p0_interruption_s |        30 |   0.2973 |   0.2973 |      0      |       0      |       0      |       1      |          0      |   1      |
| LINK-DOWN | proposed_pred vs proposed | p1_interruption_s |        30 |   0.2973 |   0.2973 |      0      |       0      |       0      |       1      |          0      |   1      |
| LINK-DOWN | proposed_pred vs proposed | dmr_p0p1          |        30 |   0.0012 |   0.0012 |      0      |       0      |       0      |       1      |          0      |   1      |
| CTRL-FAIL | conventional vs none      | cont              |        30 |   0.2499 |   0.0002 |      0.2497 |       0.2497 |       0.2497 |       0      |          1      |   0.0002 |
| CTRL-FAIL | conventional vs none      | p0_interruption_s |        30 |   0.063  |  60.019  |    -59.956  |     -60.1687 |     -59.7347 |       0      |         -1      |   0.0002 |
| CTRL-FAIL | conventional vs none      | p1_interruption_s |        30 |  60.019  |  60.019  |      0      |       0      |       0      |       1      |          0      |   1      |
| CTRL-FAIL | conventional vs none      | dmr_p0p1          |        30 |   0.1251 |   0.25   |     -0.1248 |      -0.1249 |      -0.1248 |       0      |         -1      |   0.0002 |
| CTRL-FAIL | proposed vs conventional  | cont              |        30 |   0.8131 |   0.2499 |      0.5633 |       0.5301 |       0.6047 |       0      |          1      |   0      |
| CTRL-FAIL | proposed vs conventional  | p0_interruption_s |        30 |   0.063  |   0.063  |      0      |       0      |       0      |       1      |          0      |   1      |
| CTRL-FAIL | proposed vs conventional  | p1_interruption_s |        30 |   0.3497 |  60.019  |    -59.6693 |     -59.8777 |     -59.457  |       0      |         -1      |   0.0002 |
| CTRL-FAIL | proposed vs conventional  | dmr_p0p1          |        30 |   0.0009 |   0.1251 |     -0.1243 |      -0.1243 |      -0.1242 |       0      |         -1      |   0.0002 |
| CTRL-FAIL | proposed_pred vs proposed | cont              |        30 |   0.8131 |   0.8131 |      0      |       0      |       0      |       1      |          0      |   1      |
| CTRL-FAIL | proposed_pred vs proposed | p0_interruption_s |        30 |   0.063  |   0.063  |      0      |       0      |       0      |       1      |          0      |   1      |
| CTRL-FAIL | proposed_pred vs proposed | p1_interruption_s |        30 |   0.3497 |   0.3497 |      0      |       0      |       0      |       1      |          0      |   1      |
| CTRL-FAIL | proposed_pred vs proposed | dmr_p0p1          |        30 |   0.0009 |   0.0009 |      0      |       0      |       0      |       1      |          0      |   1      |
| CTRL-PRE  | conventional vs none      | cont              |        30 |   0.5622 |   0.4167 |      0.1456 |       0.1452 |       0.1459 |       0      |          1      |   0.0002 |
| CTRL-PRE  | conventional vs none      | p0_interruption_s |        30 |   0.062  |  35.019  |    -34.957  |     -35.1733 |     -34.7407 |       0      |         -1      |   0.0002 |
| CTRL-PRE  | conventional vs none      | p1_interruption_s |        30 |  35.019  |  35.019  |      0      |       0      |       0      |       1      |          0      |   1      |
| CTRL-PRE  | conventional vs none      | dmr_p0p1          |        30 |   0.073  |   0.1458 |     -0.0728 |      -0.073  |      -0.0726 |       0      |         -1      |   0.0002 |
| CTRL-PRE  | proposed vs conventional  | cont              |        30 |   0.8895 |   0.5622 |      0.3273 |       0.3072 |       0.3514 |       0      |          1      |   0      |
| CTRL-PRE  | proposed vs conventional  | p0_interruption_s |        30 |   0.062  |   0.062  |      0      |       0      |       0      |       1      |          0      |   1      |
| CTRL-PRE  | proposed vs conventional  | p1_interruption_s |        30 |   0.3457 |  35.019  |    -34.6733 |     -34.8834 |     -34.45   |       0      |         -1      |   0.0002 |
| CTRL-PRE  | proposed vs conventional  | dmr_p0p1          |        30 |   0.0008 |   0.073  |     -0.0722 |      -0.0724 |      -0.072  |       0      |         -1      |   0.0002 |
| CTRL-PRE  | proposed_pred vs proposed | cont              |        30 |   0.8916 |   0.8895 |      0.002  |       0.0019 |       0.0022 |       0      |          1      |   0      |
| CTRL-PRE  | proposed_pred vs proposed | p0_interruption_s |        30 |   0.0253 |   0.062  |     -0.0367 |      -0.039  |      -0.0347 |       0      |         -1      |   0.0002 |
| CTRL-PRE  | proposed_pred vs proposed | p1_interruption_s |        30 |   0.1457 |   0.3457 |     -0.2    |      -0.2    |      -0.2    |       0      |         -1      |   0.0001 |
| CTRL-PRE  | proposed_pred vs proposed | dmr_p0p1          |        30 |   0.0004 |   0.0008 |     -0.0005 |      -0.0005 |      -0.0005 |       0      |         -1      |   0.0002 |
| PWR-INT   | conventional vs none      | cont              |        30 |   0.686  |   0.5742 |      0.1118 |       0.1112 |       0.1125 |       0      |          1      |   0      |
| PWR-INT   | conventional vs none      | p0_interruption_s |        30 |   0.063  |  25.8387 |    -25.7757 |     -25.9407 |     -25.6233 |       0      |         -1      |   0.0002 |
| PWR-INT   | conventional vs none      | p1_interruption_s |        30 |  25.2107 |  25.828  |     -0.6173 |      -0.662  |      -0.5727 |       0      |         -1      |   0.0002 |
| PWR-INT   | conventional vs none      | dmr_p0p1          |        30 |   0.1042 |   0.2129 |     -0.1088 |      -0.1094 |      -0.1082 |       0      |         -1      |   0      |
| PWR-INT   | proposed vs conventional  | cont              |        30 |   0.9145 |   0.686  |      0.2285 |       0.2195 |       0.2378 |       0      |          1      |   0      |
| PWR-INT   | proposed vs conventional  | p0_interruption_s |        30 |   0.063  |   0.063  |      0      |       0      |       0      |       1      |          0      |   1      |
| PWR-INT   | proposed vs conventional  | p1_interruption_s |        30 |   0.3497 |  25.2107 |    -24.861  |     -25.0324 |     -24.7047 |       0      |         -1      |   0.0002 |
| PWR-INT   | proposed vs conventional  | dmr_p0p1          |        30 |   0.0019 |   0.1042 |     -0.1022 |      -0.1028 |      -0.1016 |       0      |         -1      |   0      |
| PWR-INT   | proposed_pred vs proposed | cont              |        30 |   0.9145 |   0.9145 |     -0      |      -0      |       0      |       0.3173 |         -1      |   1      |
| PWR-INT   | proposed_pred vs proposed | p0_interruption_s |        30 |   0.063  |   0.063  |      0      |       0      |       0      |       1      |          0      |   1      |
| PWR-INT   | proposed_pred vs proposed | p1_interruption_s |        30 |   0.3497 |   0.3497 |      0      |       0      |       0      |       1      |          0      |   1      |
| PWR-INT   | proposed_pred vs proposed | dmr_p0p1          |        30 |   0.0019 |   0.0019 |      0      |       0      |       0      |       0.3173 |          1      |   1      |
| IO-LOSS   | conventional vs none      | cont              |        30 |   0.0002 |   0.0002 |      0      |       0      |       0      |       1      |          0      |   1      |
| IO-LOSS   | conventional vs none      | p0_interruption_s |        30 |  60.019  |  60.019  |      0      |       0      |       0      |       1      |          0      |   1      |
| IO-LOSS   | conventional vs none      | p1_interruption_s |        30 |   0      |   0      |      0      |       0      |       0      |       1      |          0      |   1      |
| IO-LOSS   | conventional vs none      | dmr_p0p1          |        30 |   0.125  |   0.125  |      0      |       0      |       0      |       1      |          0      |   1      |
| IO-LOSS   | proposed vs conventional  | cont              |        30 |   0.9934 |   0.0002 |      0.9932 |       0.993  |       0.9934 |       0      |          1      |   0.0002 |
| IO-LOSS   | proposed vs conventional  | p0_interruption_s |        30 |   0.398  |  60.019  |    -59.621  |     -59.8307 |     -59.411  |       0      |         -1      |   0.0002 |
| IO-LOSS   | proposed vs conventional  | p1_interruption_s |        30 |   0      |   0      |      0      |       0      |       0      |       1      |          0      |   1      |
| IO-LOSS   | proposed vs conventional  | dmr_p0p1          |        30 |   0.0008 |   0.125  |     -0.1242 |      -0.1242 |      -0.1241 |       0      |         -1      |   0.0002 |
| IO-LOSS   | proposed_pred vs proposed | cont              |        30 |   0.9934 |   0.9934 |      0      |       0      |       0      |       1      |          0      |   1      |
| IO-LOSS   | proposed_pred vs proposed | p0_interruption_s |        30 |   0.398  |   0.398  |      0      |       0      |       0      |       1      |          0      |   1      |
| IO-LOSS   | proposed_pred vs proposed | p1_interruption_s |        30 |   0      |   0      |      0      |       0      |       0      |       1      |          0      |   1      |
| IO-LOSS   | proposed_pred vs proposed | dmr_p0p1          |        30 |   0.0008 |   0.0008 |      0      |       0      |       0      |       1      |          0      |   1      |
| PHYS-DMG  | conventional vs none      | cont              |        30 |   0.2499 |   0.0002 |      0.2497 |       0.2497 |       0.2497 |       0      |          1      |   0.0002 |
| PHYS-DMG  | conventional vs none      | p0_interruption_s |        30 |   0.063  |  60.019  |    -59.956  |     -60.1753 |     -59.74   |       0      |         -1      |   0.0002 |
| PHYS-DMG  | conventional vs none      | p1_interruption_s |        30 |  60.019  |  60.019  |      0      |       0      |       0      |       1      |          0      |   1      |
| PHYS-DMG  | conventional vs none      | dmr_p0p1          |        30 |   0.1251 |   0.25   |     -0.1248 |      -0.1249 |      -0.1248 |       0      |         -1      |   0.0002 |
| PHYS-DMG  | proposed vs conventional  | cont              |        30 |   0.8131 |   0.2499 |      0.5633 |       0.5301 |       0.6047 |       0      |          1      |   0      |
| PHYS-DMG  | proposed vs conventional  | p0_interruption_s |        30 |   0.063  |   0.063  |      0      |       0      |       0      |       1      |          0      |   1      |
| PHYS-DMG  | proposed vs conventional  | p1_interruption_s |        30 |   0.3497 |  60.019  |    -59.6693 |     -59.8733 |     -59.463  |       0      |         -1      |   0.0002 |
| PHYS-DMG  | proposed vs conventional  | dmr_p0p1          |        30 |   0.0009 |   0.1251 |     -0.1243 |      -0.1243 |      -0.1242 |       0      |         -1      |   0.0002 |
| PHYS-DMG  | proposed_pred vs proposed | cont              |        30 |   0.8131 |   0.8131 |      0      |       0      |       0      |       1      |          0      |   1      |
| PHYS-DMG  | proposed_pred vs proposed | p0_interruption_s |        30 |   0.063  |   0.063  |      0      |       0      |       0      |       1      |          0      |   1      |
| PHYS-DMG  | proposed_pred vs proposed | p1_interruption_s |        30 |   0.3497 |   0.3497 |      0      |       0      |       0      |       1      |          0      |   1      |
| PHYS-DMG  | proposed_pred vs proposed | dmr_p0p1          |        30 |   0.0009 |   0.0009 |      0      |       0      |       0      |       1      |          0      |   1      |
| FREE      | conventional vs none      | p0_interruption_s |        30 |   0      |   0      |      0      |       0      |       0      |       1      |          0      |   1      |
| FREE      | conventional vs none      | p1_interruption_s |        30 |   0      |   0      |      0      |       0      |       0      |       1      |          0      |   1      |
| FREE      | conventional vs none      | dmr_p0p1          |        30 |   0      |   0      |      0      |       0      |       0      |       1      |          0      |   1      |
| FREE      | proposed vs conventional  | p0_interruption_s |        30 |   0      |   0      |      0      |       0      |       0      |       1      |          0      |   1      |
| FREE      | proposed vs conventional  | p1_interruption_s |        30 |   0      |   0      |      0      |       0      |       0      |       1      |          0      |   1      |
| FREE      | proposed vs conventional  | dmr_p0p1          |        30 |   0      |   0      |      0      |       0      |       0      |       1      |          0      |   1      |
| FREE      | proposed_pred vs proposed | p0_interruption_s |        30 |   0      |   0      |      0      |       0      |       0      |       1      |          0      |   1      |
| FREE      | proposed_pred vs proposed | p1_interruption_s |        30 |   0      |   0      |      0      |       0      |       0      |       1      |          0      |   1      |
| FREE      | proposed_pred vs proposed | dmr_p0p1          |        30 |   0      |   0      |      0      |       0      |       0      |       1      |          0      |   1      |

## Seeds in which every affected service met its max. downtime (Fisher)

| fault     | comparison                | seeds_all_ok_a   | seeds_all_ok_b   |   fisher_p |   odds_ratio |   p_holm |
|:----------|:--------------------------|:-----------------|:-----------------|-----------:|-------------:|---------:|
| SVC-CRASH | conventional vs none      | 30/30            | 0/30             |     0      |          inf |   0      |
| SVC-CRASH | proposed vs conventional  | 30/30            | 30/30            |     1      |          nan |   1      |
| SVC-CRASH | proposed_pred vs proposed | 30/30            | 30/30            |     1      |          nan |   1      |
| SVC-HANG  | conventional vs none      | 0/30             | 0/30             |     1      |          nan |   1      |
| SVC-HANG  | proposed vs conventional  | 30/30            | 0/30             |     0      |          inf |   0      |
| SVC-HANG  | proposed_pred vs proposed | 30/30            | 30/30            |     1      |          nan |   1      |
| CPU-OVL   | conventional vs none      | 0/9              | 0/9              |     1      |          nan |   1      |
| CPU-OVL   | proposed vs conventional  | 0/9              | 0/9              |     1      |          nan |   1      |
| CPU-OVL   | proposed_pred vs proposed | 0/9              | 0/9              |     1      |          nan |   1      |
| MEM-PRS   | conventional vs none      | 10/18            | 0/18             |     0.0003 |          inf |   0.0103 |
| MEM-PRS   | proposed vs conventional  | 18/18            | 10/18            |     0.0029 |          inf |   0.0839 |
| MEM-PRS   | proposed_pred vs proposed | 18/18            | 18/18            |     1      |          nan |   1      |
| NET-DLY   | conventional vs none      | 0/30             | 0/30             |     1      |          nan |   1      |
| NET-DLY   | proposed vs conventional  | 0/30             | 0/30             |     1      |          nan |   1      |
| NET-DLY   | proposed_pred vs proposed | 0/30             | 0/30             |     1      |          nan |   1      |
| LINK-DOWN | conventional vs none      | 0/30             | 0/30             |     1      |          nan |   1      |
| LINK-DOWN | proposed vs conventional  | 0/30             | 0/30             |     1      |          nan |   1      |
| LINK-DOWN | proposed_pred vs proposed | 0/30             | 0/30             |     1      |          nan |   1      |
| CTRL-FAIL | conventional vs none      | 0/30             | 0/30             |     1      |          nan |   1      |
| CTRL-FAIL | proposed vs conventional  | 8/30             | 0/30             |     0.0046 |          inf |   0.1281 |
| CTRL-FAIL | proposed_pred vs proposed | 8/30             | 8/30             |     1      |            1 |   1      |
| CTRL-PRE  | conventional vs none      | 0/30             | 0/30             |     1      |          nan |   1      |
| CTRL-PRE  | proposed vs conventional  | 8/30             | 0/30             |     0.0046 |          inf |   0.1281 |
| CTRL-PRE  | proposed_pred vs proposed | 8/30             | 8/30             |     1      |            1 |   1      |
| PWR-INT   | conventional vs none      | 0/30             | 0/30             |     1      |          nan |   1      |
| PWR-INT   | proposed vs conventional  | 30/30            | 0/30             |     0      |          inf |   0      |
| PWR-INT   | proposed_pred vs proposed | 30/30            | 30/30            |     1      |          nan |   1      |
| IO-LOSS   | conventional vs none      | 0/30             | 0/30             |     1      |          nan |   1      |
| IO-LOSS   | proposed vs conventional  | 0/30             | 0/30             |     1      |          nan |   1      |
| IO-LOSS   | proposed_pred vs proposed | 0/30             | 0/30             |     1      |          nan |   1      |
| PHYS-DMG  | conventional vs none      | 0/30             | 0/30             |     1      |          nan |   1      |
| PHYS-DMG  | proposed vs conventional  | 8/30             | 0/30             |     0.0046 |          inf |   0.1281 |
| PHYS-DMG  | proposed_pred vs proposed | 8/30             | 8/30             |     1      |            1 |   1      |

## Fault-free run: overhead and false positives

| strategy      |   runs |   cpu_mean |   mem_mean |   standby_cpu |   standby_mem |   sync_mbps |   false_declarations |   alarms |   shed |   migrations |   false_failovers |   dmr_all_pct |
|:--------------|-------:|-----------:|-----------:|--------------:|--------------:|------------:|---------------------:|---------:|-------:|-------------:|------------------:|--------------:|
| none          |     30 |     33.774 |      40.25 |           0   |           0   |       0     |                    0 |        0 |      0 |            0 |                 0 |             0 |
| conventional  |     30 |     40.474 |      45.45 |           6.4 |           5.2 |      10.752 |                    0 |        0 |      0 |            0 |                 0 |             0 |
| proposed      |     30 |     41.174 |      45.45 |           6.4 |           5.2 |      10.24  |                    0 |        0 |      0 |            0 |                 0 |             0 |
| proposed_pred |     30 |     41.174 |      45.45 |           6.4 |           5.2 |      10.24  |                    0 |        0 |      0 |            0 |                 0 |             0 |

## Predictor (CTRL-PRE)

|                          |       0 |
|:-------------------------|--------:|
| runs                     |  30     |
| alarm_before_failure_pct | 100     |
| lead_median_s            |   6.358 |
| lead_min_s               |   5.936 |
| lead_p05_s               |   6.027 |

## Weight sensitivity (proposed)

| fault     | wtag      |   valid_frac |   p1_int |   p0_int |    dmr |
|:----------|:----------|-------------:|---------:|---------:|-------:|
| CPU-OVL   | default   |       0.9968 |   1.25   |    0.213 | 0.0135 |
| CPU-OVL   | equal     |       0.9968 |   1.25   |    0.213 | 0.0135 |
| CPU-OVL   | headroom  |       0.9968 |   1.25   |    0.213 | 0.0135 |
| CPU-OVL   | health    |       0.9968 |   1.25   |    0.213 | 0.0135 |
| CPU-OVL   | latency   |       0.9968 |   1.25   |    0.213 | 0.0135 |
| CPU-OVL   | migration |       0.9968 |   1.25   |    0.213 | 0.0135 |
| CTRL-FAIL | default   |       0.9991 |   0.3497 |    0.063 | 0.0009 |
| CTRL-FAIL | equal     |       0.9991 |   0.3497 |    0.063 | 0.0009 |
| CTRL-FAIL | headroom  |       0.9991 |   0.3497 |    0.063 | 0.0009 |
| CTRL-FAIL | health    |       0.9991 |   0.3497 |    0.063 | 0.0009 |
| CTRL-FAIL | latency   |       0.9991 |   0.3497 |    0.063 | 0.0009 |
| CTRL-FAIL | migration |       0.9991 |   0.3497 |    0.063 | 0.0009 |
| CTRL-PRE  | default   |       0.9992 |   0.3457 |    0.062 | 0.0008 |
| CTRL-PRE  | equal     |       0.9992 |   0.3457 |    0.062 | 0.0008 |
| CTRL-PRE  | headroom  |       0.9992 |   0.3457 |    0.062 | 0.0008 |
| CTRL-PRE  | health    |       0.9992 |   0.3457 |    0.062 | 0.0008 |
| CTRL-PRE  | latency   |       0.9992 |   0.3457 |    0.062 | 0.0008 |
| CTRL-PRE  | migration |       0.9992 |   0.3457 |    0.062 | 0.0008 |
| PHYS-DMG  | default   |       0.9991 |   0.3497 |    0.063 | 0.0009 |
| PHYS-DMG  | equal     |       0.9991 |   0.3497 |    0.063 | 0.0009 |
| PHYS-DMG  | headroom  |       0.9991 |   0.3497 |    0.063 | 0.0009 |
| PHYS-DMG  | health    |       0.9991 |   0.3497 |    0.063 | 0.0009 |
| PHYS-DMG  | latency   |       0.9991 |   0.3497 |    0.063 | 0.0009 |
| PHYS-DMG  | migration |       0.9991 |   0.3497 |    0.063 | 0.0009 |
| PWR-INT   | default   |       0.9981 |   0.3497 |    0.063 | 0.0019 |
| PWR-INT   | equal     |       0.9981 |   0.3497 |    0.063 | 0.0019 |
| PWR-INT   | headroom  |       0.9981 |   0.3497 |    0.063 | 0.0019 |
| PWR-INT   | health    |       0.9981 |   0.3497 |    0.063 | 0.0019 |
| PWR-INT   | latency   |       0.9981 |   0.3497 |    0.063 | 0.0019 |
| PWR-INT   | migration |       0.9981 |   0.3497 |    0.063 | 0.0019 |