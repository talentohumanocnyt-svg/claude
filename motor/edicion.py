"""Edición: cada toma con movimiento + transiciones + color/grano/VHS + subtítulos + audio final."""
import random
from pathlib import Path
from PIL import Image, ImageDraw
from .util import run, log, duracion, W, H, FPS, FUENTES, HORIZONTAL

CW, CH = int(W * 1.1) // 2 * 2, int(H * 1.1) // 2 * 2
XFADE = {"fade", "slideleft", "slideup", "zoomin", "circleopen", "smoothleft", "radial", "hblur", "pixelize", "distance",
         "fadeblack", "fadewhite", "dissolve", "wipeleft", "wipeup"}


def _sacudida(var, activo):
    if not activo:
        return "0"
    return f"(26*sin({var}*71)*max(0,1-{var}/0.5))"


def _filtro_toma(toma, ed, L, idx, rr, primera):
    mov = ed.get("movimiento", "kenburns")
    shake = ed.get("sacudida_gancho") and primera
    tr = ed.get("transicion", "corte")
    td = float(ed.get("trans_dur", 0.15))
    f = []
    if toma["tipo"] == "video":
        f.append(f"fps={FPS},scale={CW}:{CH}:force_original_aspect_ratio=increase,crop={CW}:{CH},setsar=1")
        if mov == "punch":
            z = f"(1+0.16*max(0,1-t/0.22)+0.05*t/{L:.3f})"
        elif mov == "kenburns":
            z = f"(1+0.08*t/{L:.3f})" if rr.random() < 0.6 else f"(1.08-0.08*t/{L:.3f})"
        else:
            z = "1"
        if z != "1":
            f.append(f"scale=w='2*trunc({CW}*{z}/2)':h='2*trunc({CH}*{z}/2)':eval=frame")
        sx, sy = _sacudida("t", shake), _sacudida("t", shake).replace("71", "53")
        if mov == "mano":
            f.append(f"crop={W}:{H}:x='(iw-{W})/2+30*sin(t*1.7)+12*sin(t*4.3)+{sx}':y='(ih-{H})/2+40*sin(t*1.3+1)+14*sin(t*3.7)+{sy}'")
        else:
            f.append(f"crop={W}:{H}:x='(iw-{W})/2+{sx}':y='(ih-{H})/2+{sy}'")
    else:
        n = max(1, int(round(L * FPS)))
        k2 = 1.5 if HORIZONTAL else 2  # lienzo grande = zoom suave (en horizontal algo menor para que no tarde tanto)
        f.append(f"scale={int(CW*k2)//2*2}:{int(CH*k2)//2*2}:force_original_aspect_ratio=increase,crop={int(CW*k2)//2*2}:{int(CH*k2)//2*2},setsar=1")
        if mov == "punch":
            z = f"if(lt(on,7),1.2-0.2*on/7,1+0.07*(on-7)/{n})"
        elif mov == "kenburns":
            z = rr.choice([f"1+0.14*on/{n}", f"1.14-0.14*on/{n}", "1.1"])
        elif mov == "mano":
            z = "1.08"
        else:
            z = f"1+0.03*on/{n}"
        tt = "(on/30)"
        sx = _sacudida(tt, shake).replace("26*", "52*")
        sy = sx.replace("71", "53")
        if mov == "kenburns" and z == "1.1":
            d = rr.choice([1, -1])
            x = f"iw/2-(iw/zoom/2)+{d}*(iw*0.04)*(on/{n}-0.5)*2"
        elif mov == "mano":
            x = f"iw/2-(iw/zoom/2)+60*sin({tt}*1.7)+24*sin({tt}*4.3)"
        else:
            x = "iw/2-(iw/zoom/2)"
        y = "ih/2-(ih/zoom/2)" + ("+80*sin((on/30)*1.3+1)" if mov == "mano" else "")
        f.append(f"zoompan=z='{z}':x='{x}+{sx}':y='{y}+{sy}':d={n}:s={W}x{H}:fps={FPS}")
    # transiciones dentro de la toma
    if not primera:
        if tr == "flash":
            f.append(f"fade=t=in:st=0:d={td:.2f}:color=white")
        elif tr == "glitch":
            f.append(f"rgbashift=rh=-22:bh=22:gv=6:enable='lt(t,{td:.2f})'")
            f.append(f"noise=alls=70:allf=t:enable='lt(t,{td:.2f})'")
        elif tr == "negro":
            f.append(f"fade=t=in:st=0:d={max(td,0.2):.2f}")
    else:
        f.append("fade=t=in:st=0:d=0.08:color=white" if tr in ("flash",) else "null")
    if tr == "negro":
        f.append(f"fade=t=out:st={max(0, L - max(td,0.2)):.2f}:d={max(td,0.2):.2f}")
    f.append("format=yuv420p")
    return ",".join(f)


def render_toma(toma, ed, L, idx, carpeta, primera, rr):
    sal = Path(carpeta) / f"seg_{idx:03d}.mp4"
    fil = _filtro_toma(toma, ed, L, idx, rr, primera)
    if toma["tipo"] == "video":
        dv = toma.get("dur") or duracion(toma["ruta"])
        ss = rr.uniform(0, max(0, dv - L - 0.3)) if dv > L + 0.5 else 0
        ent = ["-ss", f"{ss:.2f}", "-stream_loop", "-1", "-i", toma["ruta"]]
    else:
        ent = ["-i", toma["ruta"]]
    cmd = ["ffmpeg", "-y", "-v", "error", *ent, "-t", f"{L:.3f}", "-vf", fil, "-an", "-r", str(FPS),
           "-c:v", "libx264", "-preset", "veryfast", "-crf", "17", "-pix_fmt", "yuv420p", str(sal)]
    try:
        run(cmd)
    except RuntimeError as e:
        log("Toma falló, uso versión simple:", str(e)[-300:])
        simple = f"scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H},fps={FPS},format=yuv420p"
        ent2 = ent if toma["tipo"] == "video" else ["-loop", "1", "-i", toma["ruta"]]
        run(["ffmpeg", "-y", "-v", "error", *ent2, "-t", f"{L:.3f}", "-vf", simple, "-an", "-c:v", "libx264",
             "-preset", "veryfast", "-crf", "18", str(sal)])
    return sal


def _lineas_vhs(ruta):
    im = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    for y in range(0, H, 4):
        d.line([(0, y), (W, y)], fill=(0, 0, 0, 46), width=1)
    im.save(ruta)
    return ruta


def montar(tomas, ed, carpeta, base):
    """tomas: [{tipo, ruta, dur(src), largo}] -> video base sin subtítulos."""
    rr = random.Random(11)
    tr = ed.get("transicion", "corte")
    td = float(ed.get("trans_dur", 0.3))
    usa_xfade = tr in XFADE and len(tomas) > 1
    segs = []
    for i, t in enumerate(tomas):
        L = t["largo"] + (td if usa_xfade and i < len(tomas) - 1 else 0)
        segs.append(render_toma(t, ed, L, i, carpeta, i == 0, rr))
        log(f"  toma {i+1}/{len(tomas)} lista")
    if usa_xfade:
        try:
            ent, fil, prev, off = [], [], "0:v", 0.0
            for i, s in enumerate(segs):
                ent += ["-i", str(s)]
            for i in range(1, len(segs)):
                off += tomas[i - 1]["largo"]
                out = f"x{i}"
                fil.append(f"[{prev}][{i}:v]xfade=transition={tr}:duration={td:.2f}:offset={off:.3f}[{out}]")
                prev = out
            run(["ffmpeg", "-y", "-v", "error", *ent, "-filter_complex", ";".join(fil), "-map", f"[{prev}]",
                 "-c:v", "libx264", "-preset", "veryfast", "-crf", "17", "-pix_fmt", "yuv420p", str(base)])
            return base
        except RuntimeError as e:
            log("xfade falló, uso cortes:", str(e)[-300:])
            segs = [render_toma(t, {**ed, "transicion": "corte"}, t["largo"], i, carpeta, i == 0, rr) for i, t in enumerate(tomas)]
    lista = Path(carpeta) / "lista.txt"
    lista.write_text("".join(f"file '{Path(s).resolve()}'\n" for s in segs))
    run(["ffmpeg", "-y", "-v", "error", "-f", "concat", "-safe", "0", "-i", str(lista), "-c", "copy", str(base)])
    return base


def _zona_oscura(ruta, pos):
    """Degradado suave detrás de los subtítulos para que siempre se lean."""
    import numpy as np
    yc = int(H * pos)
    ys = np.arange(H)
    a = np.clip(1 - np.abs(ys - yc) / 420, 0, 1) ** 1.6 * 0.42
    alfa = (np.repeat(a[:, None], W, axis=1) * 255).astype("uint8")
    im = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    im.putalpha(Image.fromarray(alfa))
    im.save(ruta)
    return ruta


def _sacudidas(golpes):
    if not golpes:
        return "0", "0"
    tx = "+".join(f"if(between(t,{a:.2f},{a + 0.3:.2f}),{{A}}*sin((t-{a:.2f})*{{F}})*(1-(t-{a:.2f})/0.3),0)" for a in golpes)
    return tx.replace("{A}", "16").replace("{F}", "97"), tx.replace("{A}", "12").replace("{F}", "71")


def final(base, audio, ass, ed, salida, dur, carpeta, golpes=(), zona=None):
    vf = []
    if golpes:
        sx, sy = _sacudidas(golpes)
        sw, sh = int(W * 1.04) // 2 * 2, int(H * 1.04) // 2 * 2
        vf.append(f"scale={sw}:{sh},crop={W}:{H}:x='{(sw - W) // 2}+{sx}':y='{(sh - H) // 2}+{sy}'")
    c, s, w = float(ed.get("contraste", 1)), float(ed.get("saturacion", 1)), float(ed.get("calidez", 0))
    vf.append(f"eq=contrast={c:.3f}:saturation={s:.3f}")
    if abs(w) > 0.005:
        vf.append(f"colorbalance=rs={w:.3f}:bs={-w:.3f}:rm={w/2:.3f}:bm={-w/2:.3f}")
    ent = ["-i", str(base), "-i", str(audio)]
    if ed.get("vhs"):
        vf.append("rgbashift=rh=-5:bh=5,gblur=sigma=0.7")
    g = int(ed.get("grano", 0))
    if g > 0:
        vf.append(f"noise=alls={g}:allf=t+u")
    if ed.get("vineta"):
        vf.append("vignette=angle=PI/5")
    cadena = ",".join(vf)
    fontsdir = str(FUENTES).replace(":", r"\:")
    assp = str(ass).replace(":", r"\:")
    capas = []
    if ed.get("vhs"):
        capas.append(_lineas_vhs(Path(carpeta) / "lineas.png"))
    if zona:
        capas.append(_zona_oscura(Path(carpeta) / "zona.png", zona))
    fc, prev = f"[0:v]{cadena}[g0]", "g0"
    for k, c in enumerate(capas):
        ent += ["-i", str(c)]
        fc += f";[{prev}][{k + 2}:v]overlay=0:0[g{k + 1}]"
        prev = f"g{k + 1}"
    fc += f";[{prev}]ass='{assp}':fontsdir='{fontsdir}'[v]"
    run(["ffmpeg", "-y", "-v", "error", *ent, "-filter_complex", fc, "-map", "[v]", "-map", "1:a",
         "-af", "loudnorm=I=-14:TP=-1.5:LRA=11", "-ar", "48000", "-ac", "2", "-c:a", "aac", "-b:a", "192k",
         "-c:v", "libx264", "-preset", "medium", "-crf", "20", "-pix_fmt", "yuv420p", "-r", str(FPS),
         "-t", f"{dur:.3f}", "-movflags", "+faststart", str(salida)])
    return salida


def miniatura(video, salida, t=0.7):
    run(["ffmpeg", "-y", "-v", "error", "-ss", f"{t}", "-i", str(video), "-frames:v", "1", "-q:v", "3", str(salida)])
    return salida
