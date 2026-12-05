"""Translate bounded, straight-line driver shaders embedded in the local XEX.

Wrappers are generated metadata, not original game containers. Microcode is
unchanged. Vertex fetches use ordinal float4 attributes; interpolators map the
actual export register to TEXCOORDn on both stages. Complex PS81 is deferred.
"""
from pathlib import Path
import hashlib,json,struct,subprocess
ROOT=Path(__file__).resolve().parent
REF=ROOT/'external/rex-deps/dantes-inferno-nx-fad1e7e0202c98425a6dc6d267d22f06b53f47f2/shaders'

def instructions(words):
    stop=len(words)//3; result={}
    for triplet in range(len(words)//3):
        if triplet>=stop: break
        a,b,c=words[triplet*3:triplet*3+3]
        for cf in (a|((b&65535)<<32),(b>>16)|(c<<16)):
            opcode=(cf>>44)&15
            if opcode in (0,12,15): continue
            if opcode not in (1,2): raise ValueError('Not a straight-line bootstrap shader')
            address=cf&4095; count=(cf>>12)&7; sequence=(cf>>16)&4095
            stop=min(stop,address)
            assert address+count<=len(words)//3
            for i in range(count):
                instruction=tuple(words[3*(address+i):3*(address+i+1)])
                result[address+i]=(bool((sequence>>(2*i))&1),instruction)
    return result

def wrapper(words,stage):
    decoded=instructions(words)
    fetches=[i for i,(fetch,w) in sorted(decoded.items()) if fetch and (w[0]&31)==0]
    exports=sorted({w[0]&63 for fetch,w in decoded.values() if not fetch and w[0]&(1<<15)})
    samplers={}
    for fetch,w in decoded.values():
        if fetch and (w[0]&31)==1:
            register=(w[0]>>20)&31; dimension=(w[2]>>14)&3
            assert dimension==1 and register<16  # this supported subset is 2D
            samplers[register]=12
    if stage==0:
        assert all(i==62 or i<16 for i in exports)
        interpolators=max((i+1 for i in exports if i<16),default=0)
    else:
        assert exports==[0] and len(words)==12
        interpolators=1  # texture source r0, paired with the VS's export 0
    shader_offset=36
    shader=bytearray(struct.pack('>6I',0,len(words)*4,0,0xFF00,0,interpolators<<5))
    if stage==0:
        shader+=struct.pack('>3I',0,len(fetches),0)
        # Generic POSITIONn carries float4 without the translator's UV-remap
        # helper. Native vertex locations are selected by ordinal, not names.
        shader+=b''.join(struct.pack('>I',i|(ordinal<<16)) for ordinal,i in enumerate(fetches))
    else:
        shader+=struct.pack('>2I',0,1)
    shader+=b''.join(struct.pack('>I',(i<<8)|(5<<4)|i) for i in range(interpolators))
    table_offset=(shader_offset+len(shader)+3)&~3
    constants=[(2,0,256,'DriverConstants',3)]+[(3,r,1,f'DriverSampler{r}',kind) for r,kind in sorted(samplers.items())]
    table=bytearray(28+20*len(constants))
    struct.pack_into('>7I',table,0,len(table),0,0,len(constants),28,0,0)
    for index,(regset,reg,count,name,kind) in enumerate(constants):
        name_offset=len(table); table+=name.encode()+b'\0'
        table+=b'\0'*((-len(table))%4)
        type_offset=len(table); table+=struct.pack('>6HI',1,kind,1,4,1,0,0)
        struct.pack_into('>I4H2I',table,28+20*index,name_offset,regset,reg,count,0,type_offset,0)
    virtual=(table_offset+4+len(table)+3)&~3
    header=struct.pack('>9I',0x102A1101 if stage==0 else 0x102A1100,virtual,len(words)*4,
                       0x55464333,table_offset,0,shader_offset,0,0)
    out=bytearray(header)+shader
    out+=b'\0'*(table_offset-len(out));out+=struct.pack('>I',len(table))+table
    out+=b'\0'*(virtual-len(out));out+=struct.pack('>'+str(len(words))+'I',*words)
    return bytes(out),{'fetch_instructions':fetches,'exports':exports,'interpolators':interpolators,'samplers':samplers}

def main():
    image=(ROOT/'game/local-image/ufc3-image.bin').read_bytes()
    assert hashlib.sha256(image).hexdigest()=='fedb383041aaeedd6c7c1a251375c19a5e0e3263b0dc295230b66b4acdeb5296'
    packets=[]
    for offset in range(0,len(image)-12,4):
        h=struct.unpack_from('>I',image,offset)[0]
        if h>>30!=3 or (h>>8)&127!=0x2B: continue
        count=((h>>16)&16383)+1
        if count<3 or count>2048 or offset+4*(count+1)>len(image):continue
        stage,length=struct.unpack_from('>II',image,offset+4)
        if stage>1 or length!=count-2:continue
        words=struct.unpack_from('>'+str(length)+'I',image,offset+12)
        packets.append((offset,stage,words))
    unique={}
    for offset,stage,words in packets:
        if (stage,len(words)) not in ((0,12),(0,21),(0,24),(1,12)):continue
        unique.setdefault((stage,words),[]).append(f'{0x82000000+offset:08X}')
    assert len(unique)==4
    captured=[]
    for filename,expected in (
        ('vs_6D38CFA50AA12E68.bin',''),
        ('vs_1436E5446136799A.bin','')):
        path=ROOT/'reports/hardware-0.49'/filename
        data=path.read_bytes()
        record=json.loads((ROOT/'reports/hardware-runtime-summary-0.49.json').read_text())['files'][filename]
        assert hashlib.sha256(data).hexdigest()==record['sha256']
        words=struct.unpack('>'+str(len(data)//4)+'I',data)
        assert len(words) in (27,15)
        assert (0,words) not in unique
        unique[(0,words)]=[]
        captured.append((words,filename,record['sha256']))
    key=hashlib.sha256(Path(__file__).read_bytes()).hexdigest()[:16]
    work=ROOT/'build/graphics'/('bootstrap-'+key)
    for d in ('containers','hlsl','spirv','logs'): (work/d).mkdir(parents=True,exist_ok=True)
    records=[]
    for (stage,words),addresses in unique.items():
        data,metadata=wrapper(words,stage)
        name=('vs_' if stage==0 else 'ps_')+hashlib.sha256(data).hexdigest()
        (work/'containers'/(name+'.bin')).write_bytes(data)
        records.append({'name':name,'stage':stage,'words':list(words),'image_packet_addresses':addresses,
                        'wrapper_sha256':hashlib.sha256(data).hexdigest(),**metadata})
        for captured_words,filename,capture_sha in captured:
            if tuple(words)==captured_words:
                records[-1].update(capture_file='reports/hardware-0.49/'+filename,capture_sha256=capture_sha)
    common=ROOT/'build/graphics/xenosrecomp-ufc3/shader_common_ufc3.h'
    if not any((work/'hlsl').iterdir()):
        with (work/'logs/translate.log').open('w') as log:
            subprocess.run([str(ROOT/'build/graphics/host/xenos-to-hlsl.exe'),str(work/'containers'),str(work/'hlsl'),str(common),'--saltos-lineales'],stdout=log,stderr=subprocess.STDOUT,check=True)
    tools=json.loads((ROOT/'reports/graphics-shader-compilation.json').read_text())
    for row in records:
        source=work/'hlsl'/(row['name']+'.hlsl'); output=work/'spirv'/(row['name']+'.spv')
        with (work/'logs'/(row['name']+'.dxc.log')).open('w') as log:
            subprocess.run([tools['dxc'],'-spirv','-T','vs_6_6' if row['stage']==0 else 'ps_6_6','-E','main','-HV','2021','-fspv-target-env=vulkan1.2','-fvk-use-dx-layout','-Werror=parameter-usage','-Fo',str(output),str(source)],stdout=log,stderr=subprocess.STDOUT,check=True)
        subprocess.run([tools['validator'],'--target-env','vulkan1.2','--scalar-block-layout',str(output)],check=True)
        row['spirv_sha256']=hashlib.sha256(output.read_bytes()).hexdigest()
    library=work/'ufc3_bootstrap_shaders.dslib'
    subprocess.run([str(ROOT/'build/graphics/host/pack-shaders.exe'),str(work/'containers'),str(work/'spirv'),str(library)],check=True)
    report={'result':'PASS','entries':6,'vertex_entries':5,'pixel_entries':1,'library':str(library.relative_to(ROOT)),
            'sha256':hashlib.sha256(library.read_bytes()).hexdigest(),'bytes':library.stat().st_size,
            'generated_wrappers_not_original_containers':True,'unchanged_xex_microcode':True,
            'native_switch_execution':'PENDING','excluded_complex_pixel_shader_words':81,'shaders':records}
    (ROOT/'reports/graphics-bootstrap-shaders.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
    print(json.dumps({k:v for k,v in report.items() if k!='shaders'},indent=2))

if __name__=='__main__':main()
