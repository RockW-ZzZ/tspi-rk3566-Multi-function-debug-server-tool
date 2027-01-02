"""Build a complete GB2312 repertoire plus additional Unicode test cases."""
import subprocess,sys
letters=[]
for a in range(0xa1,0xf8):
    for b in range(0xa1,0xff):
        try:letters.append(bytes([a,b]).decode('gb2312'))
        except UnicodeDecodeError:pass
assert len(letters)==7445
data=(''.join(letters)+'于几英语漢字“”𠮷𰻞🚀🧰').encode()
if len(sys.argv)>1:
    subprocess.run(sys.argv[1:],input=data,check=True)
else:
    sys.stdout.buffer.write(data)
