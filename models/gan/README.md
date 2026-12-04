# GAN Experiment

## 1. Objective

- Generate synthetic expiration date images using a Generative Adversarial Network (GAN).
- Compare GAN and VAE using the same training dataset and evaluation metrics.
- Investigate the readability, realism, and diversity of generated date images.

## 2. Dataset

- Dataset: ExpDate Products-Real
- Training samples: 743
- Real evaluation samples: 733
- Image size: 128 × 32 pixels
- Image format: Grayscale PNG
- Pixel normalization: [0, 1]

The GAN and VAE experiments use the same training crops to ensure a consistent comparison. Real evaluation images are kept separate from the training dataset.

## 3. Training Configuration

| Parameter          | Value  |
| ------------------ | ------ |
| Model              | GAN    |
| Epochs             | 100    |
| Batch size         | 32     |
| Latent size        | 32     |
| Optimizer          | Adam   |
| Learning rate      | 0.0002 |
| Beta 1             | 0.5    |
| Beta 2             | 0.999  |
| Random seed        | 0      |
| Generated samples  | 500    |
| TensorFlow version | 2.22.0 |
| Keras version      | 3.15.1 |

The generator and discriminator are trained alternately using binary cross-entropy loss.

## 4. Evaluation Metrics

The GAN and VAE samples are evaluated using the shared evaluation script located at `models/vae/measure_samples.py`.

- **Readability:** The proportion of images whose OCR output matches date-like patterns.
- **Realism:** The average CNN-based score of the evaluated images.
- **Diversity:** The average normalized pixel difference between randomly selected image pairs.

The same evaluation protocol is applied to GAN samples, VAE samples, and real evaluation images.

## 5. Training Results

The GAN successfully completed 100 training epochs.

| Metric             | Final Value |
| ------------------ | ----------: |
| Discriminator Loss |      1.3308 |
| Generator Loss     |      0.7638 |

![GAN Training Loss](loss_plot.png)

Both losses fluctuated significantly during the early training stage and became more stable during later epochs. However, stable training losses do not necessarily indicate high-quality generated images.

## 6. Generated Samples

The trained generator produced 500 grayscale date images. Each image has a resolution of 128 × 32 pixels.

![GAN Generated Samples](sample_grid.png)

The generated images contain date-like characters and textures. However, some samples contain significant noise, distorted characters, and incomplete date patterns.

## 7. GAN vs VAE Comparison

### Visual Comparison

![GAN vs VAE](gan_vs_vae.png)

The displayed VAE samples generally contain clearer date structures and more recognizable characters. The GAN samples show stronger contrast and greater pixel-level variation but also contain more visual noise.

### Quantitative Comparison

| Metric            |   GAN |   VAE | Real Images |
| ----------------- | ----: | ----: | ----------: |
| Evaluated samples |   500 |   500 |         733 |
| Readability       | 0.280 | 0.580 |       0.980 |
| Realism           | 0.430 | 0.430 |       0.360 |
| Diversity         | 0.282 | 0.117 |       0.288 |
| Skipped samples   |     0 |     0 |           0 |

### Key Findings

- VAE achieved a higher readability score than GAN, with a difference of 30 percentage points.
- GAN and VAE achieved the same reported realism score.
- GAN achieved higher pixel-level diversity than VAE and a diversity score close to that of real evaluation images.
- The higher diversity of GAN samples may partly result from image noise rather than meaningful variation in date formats.
- The realism score of real images was lower than those of both generative models, indicating limitations in the CNN-based realism metric.

Overall, VAE performed better in generating readable date images, while GAN produced greater pixel-level variation under the current experimental configurations.

## 8. Experiment Outputs

| File                      | Description                               |
| ------------------------- | ----------------------------------------- |
| `train_gan.py`            | GAN training and sample generation script |
| `plot_loss.py`            | Training loss visualization script        |
| `compare_samples.py`      | GAN and VAE visual comparison script      |
| `gan_generator.keras`     | Trained generator model stored locally    |
| `samples/`                | 500 generated date images                 |
| `sample_grid.png`         | Grid of 32 generated GAN samples          |
| `training_history.json`   | Generator and discriminator loss history  |
| `run_settings.json`       | Experiment configuration                  |
| `loss_plot.png`           | Training loss visualization               |
| `evaluation_results.json` | GAN evaluation results                    |
| `gan_vs_vae.png`          | Side-by-side visual comparison            |
| `comparison_results.csv`  | Quantitative comparison results           |

The generated samples are retained in the repository so that team members can evaluate the same images without retraining the model.

The trained `.keras` model is stored locally and excluded from Git according to the repository's `.gitignore` configuration.

## 9. Reproduction Steps

Run the following commands from the PantryPilot project root directory using the backend Python virtual environment.

### Step 1: Prepare the Dataset

Download and extract the ExpDate Products-Real dataset into the expected CNN dataset directory.

Generate the shared training and real evaluation crops:

```powershell
.\backend\.venv\Scripts\python.exe models/vae/make_crops.py
```

The expected crop directories are:

- `models/vae/data/crops/train`
- `models/vae/data/crops/real_evaluation`

### Step 2: Train the GAN

```powershell
.\backend\.venv\Scripts\python.exe models/gan/train_gan.py
```

This command trains the GAN for 100 epochs, saves the generator, generates 500 synthetic images, and records the training history and experiment settings.

### Step 3: Plot Training Loss

Install Matplotlib if it is not already available:

```powershell
.\backend\.venv\Scripts\python.exe -m pip install matplotlib==3.11.2
```

Generate the training loss plot:

```powershell
.\backend\.venv\Scripts\python.exe models/gan/plot_loss.py
```

### Step 4: Evaluate GAN Samples

```powershell
.\backend\.venv\Scripts\python.exe models/vae/measure_samples.py models/gan/samples
```

### Step 5: Evaluate VAE Samples

```powershell
.\backend\.venv\Scripts\python.exe models/vae/measure_samples.py models/vae/samples
```

### Step 6: Evaluate Real Images

```powershell
.\backend\.venv\Scripts\python.exe models/vae/measure_samples.py models/vae/data/crops/real_evaluation
```

### Step 7: Generate Visual Comparison

```powershell
.\backend\.venv\Scripts\python.exe models/gan/compare_samples.py
```

The VAE samples, VAE sample grid, and shared OCR and CNN evaluation dependencies must be available before running the corresponding comparison and evaluation commands.

A fixed random seed is used to improve reproducibility, although results may vary across hardware and software environments.

## 10. Limitations

- The training dataset contains only 743 real date crops, which may limit the model's ability to learn diverse date formats.
- GAN-generated images contain noise and distorted characters, reducing their readability.
- Stable adversarial losses do not guarantee high-quality generated images.
- Pixel-based diversity may be influenced by noise and does not directly measure meaningful date variation.
- CNN-based realism scores do not necessarily reflect human judgments of image quality.
- The comparison is based on the current model configurations and a single training run for each model.
- The effect of synthetic data augmentation on CNN recognition performance has not been evaluated on held-out real images.

## 11. Conclusion

The GAN experiment successfully generated 500 synthetic date images and established a consistent evaluation process for comparing GAN, VAE, and real date images.

The experimental results indicate that VAE produces more readable date images, while GAN provides greater pixel-level diversity. Both models have limitations in generating realistic and consistently readable date labels.

Future work could focus on improving GAN training stability, reducing image noise, increasing the training dataset size, and evaluating whether synthetic images improve date recognition performance on held-out real images.
