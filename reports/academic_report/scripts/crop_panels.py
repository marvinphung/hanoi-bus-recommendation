"""Giữ phần đầu thẻ và trọng số ở độ phân giải gốc."""
from pathlib import Path
from PIL import Image
base=Path(__file__).resolve().parents[1]/'figures/demo'
for name,f in [('uc02_chi_thoi_gian',.447),('pareto_tat',.369),('pareto_bat',.66)]:
 im=Image.open(base/(name+'.png'))
 im.crop((0,48 if name=='pareto_tat' else 0,im.width,round(im.height*f))).save(base/(name+'_focus.png'))
# Hai ô đầu trong lưới ba cột là số vòng và số hành trình.
im=Image.open(base/'so_vong.png')
im.crop((0,0,round(im.width*2/3)-5,im.height)).save(base/'so_vong_focus.png')
