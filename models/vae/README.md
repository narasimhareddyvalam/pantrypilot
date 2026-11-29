# Date crops (VAE)

Makes the real date crops (ticket PP-16). The VAE (PP-17) trains on these crops, and the GAN uses the same crops, so the two can be compared fairly.

`make_crops.py` cuts the real date boxes out of the ExpDate photos as 128 x 32 grayscale PNGs.

| File | What it does |
|---|---|
| `make_crops.py` | Cuts the date boxes of the chosen photos. Saves `data/crops/train/` and `data/crops/real_evaluation/`. |

## Data

The crops come from the Products-Real part of the ExpDate dataset. Download and unzip it as the Data section of [models/cnn/README.md](../cnn/README.md) says, so that `models/cnn/data/Products-Real/train/` and `models/cnn/data/Products-Real/evaluation/` exist.

**Crops.** Every box labelled as a date (`date` or `exp`) is cut out of the grayscale photo and stretched to 128 x 32 pixels, with no padding. This uses the helpers in `models/cnn/prepare_data.py` (`load_labels`, `load_photo`, `date_boxes_from_labels`, `cut_crop`), the same crop size and the same steps the scanner's CNN uses. Boxes taller than wide (sideways dates) or under 2 pixels are skipped (none were). Each crop is saved as `<photo name>_<box number>.png`.

**Split.** Photos are counted by place in the sorted names, where place 0 is `img_00001.jpg`.

| Crops | Photos | Crops made |
|---|---|---|
| Training (the VAE learns from these) | training photos `img_00001`-`img_00340` and `img_00401`-`img_00700` (640 photos) | 743 |
| Real evaluation crops (the yardstick) | all evaluation photos `test_00001`-`test_00665` (665 photos) | 733 |

Two groups of training photos are left out on purpose: `img_00341`-`img_00400`, the photos the CNN was checked on, and `img_00701`-`img_01102`, the 402 photos no model learned from (the whole-scan test in the main README).

**Sample format.** A folder of 128 x 32 grayscale PNGs. The crops, the VAE's samples and the GAN's samples all use it.

The photos and the crops stay out of Git (`data/` is in `.gitignore`).

## Run

From the project folder, after installing `backend/requirements.txt`:

```bash
backend/.venv/bin/python models/vae/make_crops.py   # about 10 seconds
```

Windows: `backend\.venv\Scripts\python models\vae\make_crops.py`

The time is from a MacBook with an M1 chip.

## Credit

- ExpDate dataset (CC BY 4.0), created at the Korea Institute of Science and Technology (KIST). Seker, A. C., & Ahn, S. C. (2022). A generalized framework for recognition of expiration dates on product packages using fully convolutional networks. *Expert Systems with Applications*, 203, 117310. https://doi.org/10.1016/j.eswa.2022.117310
