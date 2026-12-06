"""Index bounded OBJ1 captures. This reads diagnostic data; it never executes it."""
from pathlib import Path
import argparse,struct,json,hashlib
def read_archive(path):
 if path.stat().st_size>64*1024*1024:raise ValueError('Object archive exceeds its 64 MiB limit')
 data=path.read_bytes()
 if len(data)>64*1024*1024:raise ValueError('Object archive exceeds its 64 MiB limit')
 at=0;rows=[]
 while at<len(data):
  if at+16>len(data):raise ValueError('Truncated record header')
  magic,size,ninfo,nchunks=struct.unpack_from('<4I',data,at)
  if magic!=0x314A424F or size<16 or size>8*1024*1024 or at+size>len(data):raise ValueError('Invalid OBJ1 record')
  end=at+size;pos=at+16
  if ninfo<15 or ninfo>4096 or pos+ninfo*4>end or nchunks>64:raise ValueError('Invalid metadata length')
  info=struct.unpack_from('<'+'I'*ninfo,data,pos);pos+=ninfo*4
  row=dict(file=path.name,offset=at,draw=info[0],vs=info[1],ps=info[2],primitive=info[3],elements=info[4],vertex_min=info[5],vertex_max=info[6],indexed=bool(info[7]),streams=[],chunks=[])
  streams=info[13]
  if streams>16 or ninfo!=15+streams*8:raise ValueError('Invalid stream metadata')
  for i in range(streams):
   v=info[15+i*8:23+i*8];row['streams'].append(dict(slot=v[0],stride=v[1],endian=v[2],packed17=bool(v[3]),signed=bool(v[4]),integer=bool(v[5]),packed_count=v[6],physical=f'{v[7]:08X}'))
  for i in range(nchunks):
   if pos+8>end:raise ValueError('Truncated chunk header')
   tag,length=struct.unpack_from('<II',data,pos);pos+=8
   if pos+length>end:raise ValueError('Chunk exceeds record')
   raw=data[pos:pos+length];row['chunks'].append(dict(tag=tag,bytes=length,sha256=hashlib.sha256(raw).hexdigest()))
   if tag==9 and length==24:row['viewport']=list(struct.unpack('<6f',raw))
   if tag==10 and length==16:row['ndc']=list(struct.unpack('<4f',raw))
   if tag==11 and length==16:row['scissor']=list(struct.unpack('<4I',raw))
   pos+=length
  if pos!=end:raise ValueError('Trailing bytes inside record')
  rows.append(row);at=end
 return rows
if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('directory',type=Path);a=p.parse_args()
 rows=[row for f in sorted(a.directory.glob('objetos_c*.bin')) for row in read_archive(f)]
 out=a.directory/'indice-objetos.json';out.write_text(json.dumps(dict(records=len(rows),objects=rows),indent=2))
 print(f'{len(rows)} object records indexed: {out}')
