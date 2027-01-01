"""Generate LVGL monospace glyphs from DejaVu Sans Mono (see licenses/DejaVu.txt)."""
import hashlib,pathlib,subprocess,sys
base=pathlib.Path(__file__).resolve().parents[1]
source=pathlib.Path(sys.argv[1]).resolve()
if hashlib.sha256(source.read_bytes()).hexdigest()!='39c29931201f08dd89fdba4129c76288e6baeecf7c94fe4f6a757f2b50718b1b':
    raise SystemExit('Expected DejaVu Sans Mono 2.37')
for size in (14,17,20,24):
    name='font_term_'+str(size)
    p=base/'src'/(name+'.c')
    subprocess.run(['node',sys.argv[2],'--size',str(size),'--bpp','4','--format','lvgl',
                    '--lv-include','lvgl.h','--font',str(source),'-r','0x20-0x7e,0x2500-0x257f',
                    '--no-compress','--no-kerning','--lv-font-name',name,'-o',str(p)],check=True)
    data=p.read_text(encoding='utf8').replace(str(source),source.name).replace(str(p),'src/'+p.name)
    p.write_text('/* DejaVu Sans Mono. See licenses/DejaVu.txt */\n'+data,encoding='utf8',newline='\n')
