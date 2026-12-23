from pathlib import Path
base=Path(__file__).parent
pairs={'#997B45':'#E6B75C','#8E641F':'#E5A93D','#426F68':'#4D9C8C','#A7BBC5':'#C8E6F6','#557D96':'#75B9E6','#284D64':'#3B91CE','#5B8178':'#65BDA7','#96A68A':'#AED99C','#B39570':'#F0BF79','#86ACA1':'#8FD8C2','#D6C8B2':'#F4D59E','#BAB4C9':'#C7BAE7','#8FAD8F':'#A2D8B0','#B97A63':'#F0AD9C','#8E9EAE':'#A3C9E8','#C5A667':'#F4D58A','#A290AF':'#C8B6EB','#88AEB0':'#A2DAD9','#D5C7A8':'#F4DCAC','#9C6F21':'#D5A13C','#688E9C':'#83BBD0','#D6E4DF':'#BDE4D9'}
for name in ['export.py','qgis_project.py']:
 p=base/name;s=p.read_text(encoding='utf-8')
 for old,new in pairs.items():s=s.replace(old,new)
 p.write_text(s,encoding='utf-8')
