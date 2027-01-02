"""Posproducción de la plantilla 3D: resplandor/encandilamiento, títulos y etiquetas, y un clip mp4 por beat.
Uso: python post.py carpeta_cuadros spec.json fuente.ttf salida_dir [ancho alto]
"""
import sys, os, json, glob, subprocess, math
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont


def cargar_meta(d):
    metas = {}
    for f in glob.glob(os.path.join(d, 'meta_*.json')):
        m = json.load(open(f))
        metas.update({int(k): v for k, v in m['cuadros'].items()})
    return metas


def resplandor(img, g):
    """img float32 0..1 (H,W,3). g = 0..1 cuánto encandila."""
    h, w, _ = img.shape
    lum = img.max(axis=2, keepdims=True)
    umbral = 0.72 - 0.25 * g
    bri = np.clip(img - umbral, 0, None) * (1.0 / max(0.05, 1 - umbral))
    peq = Image.fromarray((np.clip(bri, 0, 1) * 255).astype(np.uint8)).resize((w // 4, h // 4), Image.BILINEAR)
    acc = np.zeros_like(img)
    for r, k in ((2, 0.55), (7, 0.45), (22, 0.6 + 1.6 * g)):
        b = np.asarray(peq.filter(ImageFilter.GaussianBlur(r)).resize((w, h), Image.BILINEAR), dtype=np.float32) / 255
        acc += b * k
    out = img + acc * (0.7 + 1.8 * g)
    velo = max(0.0, g - 0.55) * 1.7
    if velo > 0:  # velo blanco: los ojos no ven nada
        out = out * (1 - velo * 0.85) + velo * np.array([1.0, 0.98, 0.94], dtype=np.float32)
    return np.clip(out, 0, 1)


def fuente(ruta, tam):
    return ImageFont.truetype(ruta, tam)


def texto_centrado(dr, txt, f, cx, y, w, color=(255, 255, 255), sombra=True, alfa=255):
    lineas, actual = [], ''
    if '|' in txt:
        partes = txt.split('|')
        lineas = [p.strip() for p in partes[:-1]]
        txt = partes[-1]
    for pal in txt.split():
        prueba = (actual + ' ' + pal).strip()
        if dr.textlength(prueba, font=f) > w * 0.86 and actual:
            lineas.append(actual); actual = pal
        else:
            actual = prueba
    lineas.append(actual)
    alto = f.size * 1.12
    for i, ln in enumerate(lineas):
        tw = dr.textlength(ln, font=f)
        x = cx - tw / 2; yy = y + i * alto
        if sombra:
            for dx, dy in ((0, 5), (3, 3), (0, 3)):
                dr.text((x + dx, yy + dy), ln, font=f, fill=(0, 0, 0, int(alfa * 0.55)))
        dr.text((x, yy), ln, font=f, fill=(*color, alfa))
    return y + len(lineas) * alto


def escribir(txt, u_letras):
    n = max(0, min(len(txt), int(round(len(txt) * u_letras))))
    out = txt[:n]
    return out[:-1] if out.endswith('|') else out


def etiqueta(dr, txt, f, x, y, w, h, color=(255, 255, 255), alfa=255, punto=None):
    tw = dr.textlength(txt, font=f)
    pad = 14
    m = w * 0.07  # el montaje final recorta un poco los bordes
    bx = min(max(m, x - tw / 2 - pad), w - tw - 2 * pad - m)
    by = min(max(12, y), h - f.size - 2 * pad - 12)
    dr.rounded_rectangle((bx, by, bx + tw + 2 * pad, by + f.size + 2 * pad), 10, fill=(8, 10, 18, int(alfa * 0.78)))
    dr.text((bx + pad, by + pad - 2), txt, font=f, fill=(*color, alfa))
    if punto:
        px, py = punto
        dr.line((bx + tw / 2 + pad, by + f.size + 2 * pad, px, py), fill=(*color, alfa), width=4)
        dr.ellipse((px - 9, py - 9, px + 9, py + 9), outline=(*color, alfa), width=4)


def componer(img, meta, beat, W, H, F):
    u = meta.get('u', 0)
    capa = Image.new('RGBA', (W, H), (0, 0, 0, 0))
    dr = ImageDraw.Draw(capa)
    fade = min(1.0, u * 6)
    a = int(255 * fade)
    if beat.get('titulo'):
        txt = escribir(beat['titulo'], min(1, u * 3.5))
        texto_centrado(dr, txt, F['titulo'], W / 2, H * 0.14, W, alfa=255)
    if beat.get('etiqueta') and meta.get('marca'):
        mx, my, mz = meta['marca']
        if mz > 0 and 0 <= mx <= 1 and 0 <= my <= 1:
            px, py = mx * W, my * H
            etiqueta(dr, beat['etiqueta'], F['etiqueta'], px, py - H * 0.16, W, H, (255, 255, 255), a, (px, py - 12))
    if beat.get('titulo2') and u > 0.5:
        txt = escribir(beat['titulo2'], min(1, (u - 0.5) * 5))
        texto_centrado(dr, txt, F['titulo'], W / 2, H * 0.12, W, color=(255, 255, 255))
    return Image.alpha_composite(img.convert('RGBA'), capa).convert('RGB')


def main():
    d, spec_f, ttf, salida = sys.argv[1:5]
    W = int(sys.argv[5]) if len(sys.argv) > 5 else 1080
    H = int(sys.argv[6]) if len(sys.argv) > 6 else 1920
    spec = json.load(open(spec_f))
    metas = cargar_meta(d)
    fps = spec.get('fps', 24)
    F = {'titulo': fuente(ttf, int(W * 0.085)), 'etiqueta': fuente(ttf, int(W * 0.045))}
    os.makedirs(salida, exist_ok=True)
    n = 0; clips = []
    for i, b in enumerate(spec['beats']):
        cuantos = max(1, round(b['dur'] * fps))
        ruta = os.path.join(salida, f'beat_{i:02d}.mp4')
        ff = subprocess.Popen(['ffmpeg', '-y', '-v', 'error', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', f'{W}x{H}', '-r', str(fps), '-i', '-',
                               '-c:v', 'libx264', '-preset', 'medium', '-crf', '17', '-pix_fmt', 'yuv420p', ruta], stdin=subprocess.PIPE)
        for k in range(cuantos):
            f = os.path.join(d, f'{n:05d}.png')
            meta = metas.get(n, {'u': k / max(1, cuantos - 1), 'deslumbre': 0})
            im = np.asarray(Image.open(f).convert('RGB'), dtype=np.float32) / 255
            im = resplandor(im, float(meta.get('deslumbre', 0)))
            pil = Image.fromarray((im * 255).astype(np.uint8)).resize((W, H), Image.LANCZOS)
            pil = pil.filter(ImageFilter.UnsharpMask(radius=2, percent=60, threshold=2))
            pil = componer(pil, meta, b, W, H, F)
            ff.stdin.write(pil.tobytes())
            n += 1
        ff.stdin.close(); ff.wait()
        clips.append(ruta)
    print(json.dumps(clips))


if __name__ == '__main__':
    main()
