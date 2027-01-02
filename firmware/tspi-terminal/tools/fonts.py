"""Compile a subset of Noto Sans SC VF for LVGL 9.0 using fontTools and lv_font_conv."""
import sys, pathlib, subprocess, re, os
from fontTools import subset
from fontTools.ttLib import TTFont
from fontTools.varLib.instancer import instantiateVariableFont
base=pathlib.Path(__file__).resolve().parents[1]
os.chdir(base)
chars=''.join(sorted(set(''.join(re.findall(r'[\u3400-\u9fff，。、·°℃：→？]',pathlib.Path('src/view.c').read_text('utf8'))))))
for file in ('work.inc','hid.inc','browser.inc','viewer.inc','ai.inc','modbus.inc','console.inc','net.inc','theme.inc'):
 chars=''.join(sorted(set(chars+''.join(re.findall(r'[\u3400-\u9fff，。、·°℃：→？]',(base/'src'/file).read_text('utf8'))))))
chars=''.join(sorted(set(chars+'设备不可用或参数无效串口已断开网关未响应处理中串口已关闭请求失败请检查设备和服务操作未成功没有有线网关日志已停止正在记录已发送数据盘不可写已停存日志蜂窝操作已完成请先连接串口并检查数据盘请先确认内容请填写发送已打开其他还有操作正在运行端口波特率')))
for source in ('hub.py','disk.py','control.py','upgrade.py','isp.py','netcheck.py','wireless.py','tailnet.py'):
 chars=''.join(sorted(set(chars+''.join(re.findall(r'[\u3400-\u9fff，。、·℃：→？]',(base/'linux'/source).read_text('utf8'))))))
chars=''.join(sorted(set(chars+'←↑→↓我的工具箱电子工程计算与调试')))
text=''.join(map(chr,range(32,127)))+chars
font=TTFont(sys.argv[1])
missing=set(text)-{chr(c) for c in font.getBestCmap()}
assert not missing,missing
o=subset.Options()
o.layout_features=[];o.hinting=False
s=subset.Subsetter(options=o);s.populate(text=text);s.subset(font)
pathlib.Path('build').mkdir(exist_ok=True)
for size,weight in [(20,500),(24,560),(29,620),(36,690)]:
 f=instantiateVariableFont(font,{'wght':weight},inplace=False)
 f.save('build/sub.ttf')
 name='font_'+str(size)
 subprocess.check_call(['node',sys.argv[2],'--size',str(size),'--bpp','4','--format','lvgl','--lv-include','lvgl.h','--font','build/sub.ttf','-r','0x20-0x7e','--symbols',chars or 'A','--no-compress','--no-kerning','--lv-font-name',name,'-o','src/'+name+'.c'])
print('Subsets built',len(text))
