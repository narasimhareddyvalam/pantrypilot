# Date crops and sample measures (VAE)

Makes the real date crops and the script that scores generated date images (ticket PP-16). The VAE (PP-17) trains on these crops, and the GAN uses the same crops and the same script, so the two can be compared fairly.

1. `make_crops.py` cuts the real date boxes out of the ExpDate photos as 128 x 32 grayscale PNGs.
2. `measure_samples.py` scores any folder of 128 x 32 grayscale PNGs: readability, realism and diversity.

| File | What it does |
|---|---|
| `make_crops.py` | Cuts the date boxes of the chosen photos. Saves `data/crops/train/` and `data/crops/real_evaluation/`. |
| `measure_samples.py` | Prints readability, realism and diversity for one folder of PNGs. |

## Data

The crops come from the Products-Real part of the ExpDate dataset. Download and unzip it as the Data section of [models/cnn/README.md](../cnn/README.md) says, so that `models/cnn/data/Products-Real/train/` and `models/cnn/data/Products-Real/evaluation/` exist.

**Crops.** Every box labelled as a date (`date` or `exp`) is cut out of the grayscale photo and stretched to 128 x 32 pixels, with no padding. This uses the helpers in `models/cnn/prepare_data.py` (`load_labels`, `load_photo`, `date_boxes_from_labels`, `cut_crop`), the same crop size and the same steps the scanner's CNN uses. Boxes taller than wide (sideways dates) or under 2 pixels are skipped (none were). Each crop is saved as `<photo name>_<box number>.png`.

**Split.** Photos are counted by place in the sorted names, where place 0 is `img_00001.jpg`.

| Crops | Photos | Crops made |
|---|---|---|
| Training (the VAE learns from these) | training photos `img_00001`-`img_00340` and `img_00401`-`img_00700` (640 photos) | 743 |
| Real evaluation crops (the yardstick) | all evaluation photos `test_00001`-`test_00665` (665 photos) | 733 |

Two groups of training photos are left out on purpose: `img_00341`-`img_00400`, the photos the CNN was checked on, and `img_00701`-`img_01102`, the 402 photos no model learned from (the whole-scan test in the main README).

**Sample format.** A folder of 128 x 32 grayscale PNGs. The crops, the VAE's samples and the GAN's samples all use it, so `measure_samples.py` works on any of them.

The photos and the crops stay out of Git (`data/` is in `.gitignore`).

## Run

From the project folder, after installing `backend/requirements.txt`:

```bash
backend/.venv/bin/python models/vae/make_crops.py                                            # about 10 seconds
backend/.venv/bin/python models/vae/measure_samples.py models/vae/data/crops/real_evaluation  # about 15 seconds
```

Windows: `backend\.venv\Scripts\python models\vae\make_crops.py`, then `backend\.venv\Scripts\python models\vae\measure_samples.py models\vae\data\crops\real_evaluation`

Times are from a MacBook with an M1 chip.

## Measures

- **Readability:** the share of pictures where the scanner's text reader (`read_text` in `models/cnn/read_date.py`, reading the whole picture as one line) reads something that `looks_like_date` accepts.
- **Realism:** the average date score (0 to 1) that the scanner's CNN (`models/cnn/date_cnn.keras`, as committed) gives the pictures.
- **Diversity:** the average pixel difference between 2,000 random pairs of pictures (seed 0), from 0 (all the same) to 1.

## Results

Measured once on Nov 29, 2026.

| Samples | Readability | Realism | Diversity |
|---|---|---|---|
| Real evaluation crops (the yardstick) | 0.98 | 0.36 | 0.288 |

Known limits:
- Realism is only a stand-in. The CNN learned from whole text lines, like "Best Before: 21.01.22", not from tight date boxes, so even the real date crops score only 0.36. Generated samples should be compared with this row, not with 1.
- Readability uses the scanner's simple date check, where two groups of digits with a separator count, so a blurry picture can still pass.
- Diversity counts every pixel, so background brightness counts as much as the digits, and random noise would score high. It should be read together with the other two.
- Every box is stretched to 128 x 32, the same as the CNN, so long dates look squeezed.

## Credit

- ExpDate dataset (CC BY 4.0), created at the Korea Institute of Science and Technology (KIST). Seker, A. C., & Ahn, S. C. (2022). A generalized framework for recognition of expiration dates on product packages using fully convolutional networks. *Expert Systems with Applications*, 203, 117310. https://doi.org/10.1016/j.eswa.2022.117310
- [RapidOCR](https://github.com/RapidAI/RapidOCR) (Apache-2.0), which runs PaddleOCR's PP-OCRv6 models.
