"""Pinta imágenes con un modelo SDXL rápido en la CPU del runner (gratis, sin cupo diario). Corre en su propio venv.
Uso: python pintar.py trabajos.json   ->  [{"prompt":..., "salida":..., "semilla":...}]"""
import json, sys, time, gc
import torch
from diffusers import StableDiffusionXLPipeline, DPMSolverSinglestepScheduler
torch.set_num_threads(4)
trab = json.load(open(sys.argv[1]))
t = time.time()
p = StableDiffusionXLPipeline.from_pretrained("Lykon/dreamshaper-xl-lightning", torch_dtype=torch.bfloat16, variant="fp16", use_safetensors=True)
p.scheduler = DPMSolverSinglestepScheduler.from_config(p.scheduler.config, use_karras_sigmas=True, lower_order_final=True)
p.vae.to(torch.float32); p.vae.enable_tiling(); p.set_progress_bar_config(disable=True)
print("modelo listo", round(time.time() - t), "s", flush=True)
t_ini = time.time()
for k, x in enumerate(trab):
    if x.get("extra") and time.time() - t_ini > 45 * 60:  # en un computador lento se queda con la primera opción de cada frase
        print("imagen: tope de tiempo, sin segundas opciones", flush=True)
        break
    t = time.time()
    g = torch.Generator("cpu").manual_seed(int(x["semilla"]))
    with torch.inference_mode():
        lat = p(x["prompt"], num_inference_steps=5, guidance_scale=1.0, width=768, height=1344, generator=g, output_type="latent").images
        im = p.vae.decode(lat.to(torch.float32) / p.vae.config.scaling_factor, return_dict=False)[0]
    p.image_processor.postprocess(im.float(), output_type="pil")[0].save(x["salida"], quality=95)
    gc.collect()
    print("imagen", k + 1, "/", len(trab), round(time.time() - t), "s", flush=True)
