"""Export both READMEs from actual LVGL --render frames. No live data or credentials."""
import argparse
from pathlib import Path
from PIL import Image

PAGES={
    "home": "00",
    "home-ivory": "00-ivory",
    "home-pink": "00-pink",
    "home-landscape": "00-90",
    "home-landscape-ivory": "00-90-ivory",
    "home-landscape-pink": "00-90-pink"
}
def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("frames",type=Path)
    parser.add_argument("--output",type=Path,default=Path(__file__).resolve().parents[1]/"docs"/"images")
    args=parser.parse_args()
    for lang in ("","-en"):
        for name,key in PAGES.items():
            shade=next((s for s in ("-ivory","-pink") if key.endswith(s)),"")
            frame=key.removesuffix(shade)+lang+shade
            source=args.frames/f"screen-{frame}.rgb"
            dims=(800,480) if "-90" in frame else (480,800)
            data=source.read_bytes()
            if len(data)!=3*dims[0]*dims[1]:raise ValueError(source)
            args.output.mkdir(exist_ok=True,parents=True)
            Image.frombytes("RGB",dims,data).save(args.output/f"{name}{lang}.png")
if __name__=="__main__":main()
