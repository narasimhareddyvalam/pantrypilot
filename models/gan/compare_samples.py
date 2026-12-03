import os
from PIL import Image, ImageDraw, ImageFont

GAN_DIR = os.path.dirname(os.path.abspath(__file__))
GAN_GRID = os.path.join(GAN_DIR, "sample_grid.png")
VAE_GRID = os.path.join(GAN_DIR, "..", "vae", "sample_grid.png")
OUTPUT_FILE = os.path.join(GAN_DIR, "gan_vs_vae.png")

gan_image = Image.open(GAN_GRID).convert("RGB")
vae_image = Image.open(VAE_GRID).convert("RGB")

canvas = Image.new("RGB", (1084,336), (255, 255, 255))

canvas.paste(gan_image, (20, 60))
canvas.paste(vae_image, (552, 60))
draw = ImageDraw.Draw(canvas)
font = ImageFont.load_default(size=20)
draw.text((542, 20), "GAN vs VAE - Generated Date Crops",
          fill="black", font=font, anchor="mm")
draw.text((276, 45), "GAN ",fill="black", font=font, anchor="mm")
draw.text((808, 45), "VAE ",fill="black", font=font, anchor="mm")
canvas.save(OUTPUT_FILE)
canvas.show()