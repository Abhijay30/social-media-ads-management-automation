import hashlib
import hmac
import io
import secrets
import time
from pathlib import Path
from uuid import UUID, uuid4

import httpx
from fastapi import HTTPException
from PIL import Image, ImageFont, ImageOps, UnidentifiedImageError
from psycopg.types.json import Jsonb

from . import core

Image.MAX_IMAGE_PIXELS = 16_000_000
LIMIT = 10 * 1024 * 1024


def decode_image(data):
    if not data or len(data) > LIMIT:
        raise ValueError("Images must be between 1 byte and 10 MB.")
    try:
        with Image.open(io.BytesIO(data)) as opened:
            if opened.format not in {"JPEG", "PNG", "WEBP"} or getattr(opened,"is_animated",False) or opened.width * opened.height > 16_000_000:
                raise ValueError("Use a single JPEG, PNG or WebP image under 16 megapixels.")
            return ImageOps.exif_transpose(opened).convert("RGBA")
    except (UnidentifiedImageError, Image.DecompressionBombError, OSError) as exc:
        raise ValueError("The image could not be decoded.") from exc


def write_media(conn, business_id, kind, image, metadata=None):
    folder = core.MEDIA_DIR / str(business_id)
    folder.mkdir(parents=True, exist_ok=True, mode=0o700)
    filename = str(uuid4()) + (".png" if kind == "logo" else ".jpg")
    path = folder / filename
    if kind == "logo":
        image.save(path, optimize=True)
    else:
        image.convert("RGB").save(path, quality=90, optimize=True)
    return conn.execute(
        """INSERT INTO media(business_id,kind,filename,width,height,metadata)
           VALUES (%s,%s,%s,%s,%s,%s) RETURNING id,kind,width,height,metadata""",
        (business_id, kind, filename, image.width, image.height, Jsonb(metadata or {}))
    ).fetchone()


def media_file(conn, business_id, media_id):
    row = conn.execute("SELECT filename FROM media WHERE business_id=%s AND id=%s",
                       (business_id, media_id)).fetchone()
    if not row:
        raise HTTPException(404, "Image not found.")
    path = core.MEDIA_DIR / str(business_id) / row["filename"]
    if not path.is_file():
        raise HTTPException(404, "Image file is missing.")
    return path


def media_signature(business_id, media_id, expires):
    message = f"instagram-media:{business_id}:{media_id}:{expires}".encode()
    return hmac.new(core.SECRET.encode(), message, hashlib.sha256).hexdigest()


def public_url(business_id, media_id):
    expires = int(time.time()) + 3600
    return f"{core.MEDIA_ORIGIN}/public/media/{business_id}/{media_id}?expires={expires}&sig={media_signature(business_id, media_id, expires)}"


class ImageServiceError(RuntimeError):
    pass


class ComfyUI:
    def __init__(self, config):
        self.config = config
        self.url = config.image_url

    def checkpoints(self):
        response = httpx.get(f"{self.url}/object_info/CheckpointLoaderSimple", timeout=6, trust_env=False)
        response.raise_for_status()
        return response.json()["CheckpointLoaderSimple"]["input"]["required"]["ckpt_name"][0]

    def generate(self, prompt, reference=None, *, dimensions=None, seed=None):
        with httpx.Client(base_url=self.url, timeout=15, trust_env=False) as client:
            graph = self.workflow(prompt,dimensions=dimensions,seed=seed)
            if reference is not None:
                content = io.BytesIO()
                latent = graph["4"]["inputs"]
                target = (latent["width"],latent["height"])
                ImageOps.fit(reference.convert("RGB"),target,method=Image.Resampling.LANCZOS).save(content,format="JPEG")
                upload = client.post("upload/image", files={"image": (f"{uuid4()}.jpg", content.getvalue(), "image/jpeg")})
                upload.raise_for_status()
                filename = upload.json()["name"]
                graph["4"] = {"class_type":"LoadImage", "inputs":{"image":filename}}
                graph["9"] = {"class_type":"VAEEncode", "inputs":{"pixels":["4",0],"vae":["1",2]}}
                graph["5"]["inputs"].update(latent_image=["9",0], denoise=round(1-self.config.reference_strength,2))
            response = client.post("prompt", json={"prompt": graph})
            response.raise_for_status()
            job = response.json()["prompt_id"]
            return self._wait_for_artwork(client,job)

    def recover_artwork(self, job):
        with httpx.Client(base_url=self.url,timeout=15,trust_env=False) as client:
            return self._wait_for_artwork(client,str(UUID(job)))

    def _wait_for_artwork(self, client, job):
        deadline = time.monotonic() + self.config.image_timeout
        while time.monotonic() < deadline:
            response = client.get(f"history/{job}")
            response.raise_for_status()
            history = response.json().get(job)
            if history:
                outputs = history.get("outputs",{}).get("8",{}).get("images",[])
                if not outputs:
                    raise ImageServiceError("ComfyUI could not render this workflow. Check its model and memory.")
                response = client.get("view",params={key:outputs[0][key] for key in ("filename","subfolder","type")})
                response.raise_for_status()
                return decode_image(response.content)
            time.sleep(2)
        raise ImageServiceError("ComfyUI timed out. Inspect its queue before trying again.")

    def release(self):
        try:
            httpx.post(f"{self.url}/free",json={"unload_models":True,"free_memory":True},timeout=4,trust_env=False)
        except httpx.RequestError:
            pass

    def workflow(self, prompt, *, dimensions=None, seed=None):
        cfg = self.config
        width,height = dimensions or (cfg.width,cfg.height)
        return {
            "1":{"class_type":"CheckpointLoaderSimple","inputs":{"ckpt_name":cfg.image_model}},
            "2":{"class_type":"CLIPTextEncode","inputs":{"clip":["1",1],"text":prompt}},
            "3":{"class_type":"CLIPTextEncode","inputs":{"clip":["1",1],"text":"text, words, logo, watermark, poster mockup, border, illegible text, duplicated subjects, broken anatomy, blurry"}},
            "4":{"class_type":"EmptyLatentImage","inputs":{"width":max(64,width // 8 * 8),"height":max(64,height // 8 * 8),"batch_size":1}},
            "5":{"class_type":"KSampler","inputs":{"seed":seed if seed is not None else secrets.randbits(48),"steps":cfg.steps,
                 "cfg":5.5,"sampler_name":"dpmpp_2m","scheduler":"karras","denoise":1,"model":["1",0],
                 "positive":["2",0],"negative":["3",0],"latent_image":["4",0]}},
            "6":{"class_type":"VAEDecode","inputs":{"samples":["5",0],"vae":["1",2]}},
            "8":{"class_type":"PreviewImage","inputs":{"images":["6",0]}}
        }


def font(size, bold=False):
    mac = "/System/Library/Fonts/Supplemental/Arial Bold.ttf" if bold else "/System/Library/Fonts/Supplemental/Arial.ttf"
    linux = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf" if bold else "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"
    for path in (mac, linux):
        if Path(path).is_file():
            return ImageFont.truetype(path, size)
    return ImageFont.load_default(size=size)
