# PhotoChecker on real photos (2026-12-02T19:02:25)

Python 3.12.6, Windows-11-10.0.26300-SP0. 8 licensed reference photos (`static/images/`, see `static/images/ATTRIBUTION.md`), each checked as-is and after 5 controlled degradations. Times are the median of 5 runs of `PhotoChecker.check()` per image, including JPEG decoding.

Thresholds: short side >= 640 px, Laplacian variance >= 100.0, mean brightness in [40.0, 220.0].

## Summary

| Variant | Expected | Correct |
|---------|----------|---------|
| original | pass | 8/8 |
| blur_r3 | fail sharpness | 8/8 |
| blur_r6 | fail sharpness | 8/8 |
| dark_x0.2 | fail brightness | 8/8 |
| bright_x3 | fail brightness | 3/8 |
| small_1/3 | fail size | 8/8 |

**43/48 correct overall.** Check time: median 30.9 ms, max 39.6 ms per photo.

## Every case

| Photo | Variant | Expected | Result | Short side | Laplacian var. | Mean brightness | ms | Correct |
|-------|---------|----------|--------|-----------|----------------|-----------------|----|---------|
| chamberbitter/closeup.jpg | original | pass | valid | 1071 | 182.9 | 113.8 | 29.9 | yes |
| chamberbitter/closeup.jpg | blur_r3 | fail sharpness | invalid | 1071 | 6.5 | 113.8 | 28.2 | yes |
| chamberbitter/closeup.jpg | blur_r6 | fail sharpness | invalid | 1071 | 3.0 | 113.8 | 28.0 | yes |
| chamberbitter/closeup.jpg | dark_x0.2 | fail brightness | invalid | 1071 | 8.5 | 22.3 | 27.9 | yes |
| chamberbitter/closeup.jpg | bright_x3 | fail brightness | valid | 1071 | 207.8 | 211.8 | 29.0 | **no** |
| chamberbitter/closeup.jpg | small_1/3 | fail size | invalid | 357 | 31.5 | 113.8 | 8.9 | yes |
| chamberbitter/wide.jpg | original | pass | valid | 1534 | 944.2 | 124.7 | 39.6 | yes |
| chamberbitter/wide.jpg | blur_r3 | fail sharpness | invalid | 1534 | 52.1 | 124.7 | 36.5 | yes |
| chamberbitter/wide.jpg | blur_r6 | fail sharpness | invalid | 1534 | 10.6 | 124.7 | 35.8 | yes |
| chamberbitter/wide.jpg | dark_x0.2 | fail brightness | invalid | 1534 | 39.8 | 24.5 | 35.7 | yes |
| chamberbitter/wide.jpg | bright_x3 | fail brightness | valid | 1534 | 848.8 | 219.5 | 37.9 | **no** |
| chamberbitter/wide.jpg | small_1/3 | fail size | invalid | 511 | 326.7 | 124.7 | 10.3 | yes |
| crabgrass/closeup.jpg | original | pass | valid | 750 | 101.3 | 121.9 | 16.9 | yes |
| crabgrass/closeup.jpg | blur_r3 | fail sharpness | invalid | 750 | 4.4 | 122.0 | 16.2 | yes |
| crabgrass/closeup.jpg | blur_r6 | fail sharpness | invalid | 750 | 2.6 | 122.0 | 15.8 | yes |
| crabgrass/closeup.jpg | dark_x0.2 | fail brightness | invalid | 750 | 4.8 | 24.0 | 15.7 | yes |
| crabgrass/closeup.jpg | bright_x3 | fail brightness | invalid | 750 | 43.0 | 241.4 | 15.9 | yes |
| crabgrass/closeup.jpg | small_1/3 | fail size | invalid | 250 | 18.2 | 121.9 | 6.6 | yes |
| crabgrass/wide.jpg | original | pass | valid | 1200 | 929.1 | 136.9 | 34.7 | yes |
| crabgrass/wide.jpg | blur_r3 | fail sharpness | invalid | 1200 | 25.7 | 136.9 | 32.2 | yes |
| crabgrass/wide.jpg | blur_r6 | fail sharpness | invalid | 1200 | 4.4 | 136.9 | 30.6 | yes |
| crabgrass/wide.jpg | dark_x0.2 | fail brightness | invalid | 1200 | 38.0 | 27.0 | 31.6 | yes |
| crabgrass/wide.jpg | bright_x3 | fail brightness | invalid | 1200 | 560.6 | 245.5 | 32.3 | yes |
| crabgrass/wide.jpg | small_1/3 | fail size | invalid | 400 | 254.9 | 136.9 | 8.6 | yes |
| dollarweed/closeup.jpg | original | pass | valid | 1200 | 563.8 | 102.4 | 33.4 | yes |
| dollarweed/closeup.jpg | blur_r3 | fail sharpness | invalid | 1200 | 12.9 | 102.4 | 33.3 | yes |
| dollarweed/closeup.jpg | blur_r6 | fail sharpness | invalid | 1200 | 3.9 | 102.4 | 31.9 | yes |
| dollarweed/closeup.jpg | dark_x0.2 | fail brightness | invalid | 1200 | 23.3 | 20.1 | 32.1 | yes |
| dollarweed/closeup.jpg | bright_x3 | fail brightness | valid | 1200 | 256.9 | 205.4 | 34.0 | **no** |
| dollarweed/closeup.jpg | small_1/3 | fail size | invalid | 400 | 87.3 | 102.5 | 8.4 | yes |
| dollarweed/wide.jpg | original | pass | valid | 1200 | 4639.7 | 109.2 | 39.4 | yes |
| dollarweed/wide.jpg | blur_r3 | fail sharpness | invalid | 1200 | 29.2 | 109.2 | 31.2 | yes |
| dollarweed/wide.jpg | blur_r6 | fail sharpness | invalid | 1200 | 4.2 | 109.2 | 29.5 | yes |
| dollarweed/wide.jpg | dark_x0.2 | fail brightness | invalid | 1200 | 185.4 | 21.5 | 32.5 | yes |
| dollarweed/wide.jpg | bright_x3 | fail brightness | valid | 1200 | 7416.9 | 219.3 | 37.6 | **no** |
| dollarweed/wide.jpg | small_1/3 | fail size | invalid | 400 | 545.4 | 109.2 | 8.6 | yes |
| florida_betony/closeup.jpg | original | pass | valid | 1200 | 138.9 | 136.4 | 31.2 | yes |
| florida_betony/closeup.jpg | blur_r3 | fail sharpness | invalid | 1200 | 5.2 | 136.4 | 36.2 | yes |
| florida_betony/closeup.jpg | blur_r6 | fail sharpness | invalid | 1200 | 2.8 | 136.4 | 30.0 | yes |
| florida_betony/closeup.jpg | dark_x0.2 | fail brightness | invalid | 1200 | 6.9 | 26.9 | 29.2 | yes |
| florida_betony/closeup.jpg | bright_x3 | fail brightness | invalid | 1200 | 38.8 | 243.8 | 31.1 | yes |
| florida_betony/closeup.jpg | small_1/3 | fail size | invalid | 400 | 27.0 | 136.4 | 8.3 | yes |
| florida_betony/wide.jpg | original | pass | valid | 1200 | 2493.9 | 108.1 | 34.3 | yes |
| florida_betony/wide.jpg | blur_r3 | fail sharpness | invalid | 1200 | 44.7 | 108.1 | 34.5 | yes |
| florida_betony/wide.jpg | blur_r6 | fail sharpness | invalid | 1200 | 5.2 | 108.1 | 29.3 | yes |
| florida_betony/wide.jpg | dark_x0.2 | fail brightness | invalid | 1200 | 100.3 | 21.2 | 30.7 | yes |
| florida_betony/wide.jpg | bright_x3 | fail brightness | valid | 1200 | 2310.0 | 218.7 | 36.2 | **no** |
| florida_betony/wide.jpg | small_1/3 | fail size | invalid | 400 | 611.7 | 108.1 | 9.6 | yes |

## Misses

- chamberbitter/closeup.jpg / bright_x3: mean brightness 211.8 is inside the window, so the photo was accepted.
- chamberbitter/wide.jpg / bright_x3: mean brightness 219.5 is inside the window, so the photo was accepted.
- dollarweed/closeup.jpg / bright_x3: mean brightness 205.4 is inside the window, so the photo was accepted.
- dollarweed/wide.jpg / bright_x3: mean brightness 219.3 is inside the window, so the photo was accepted.
- florida_betony/wide.jpg / bright_x3: mean brightness 218.7 is inside the window, so the photo was accepted.

The brightness check uses the **mean** grey level (M2 section 7). Brightening a photo 3x clips its highlights to white, but if enough of the photo stays mid-grey the mean can remain at or below 220. A possible improvement is to also fail photos where a large fraction of pixels is clipped (e.g. >= 250).
