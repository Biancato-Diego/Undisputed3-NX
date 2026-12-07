"""Keep AMD FP32 EASU math, fetch its twelve RGB texels directly.

The production prepass is exact-size RGBA8 UNORM. Explicit integer clamping
matches its gather sampler at the edges. No tap/edge calculation is removed;
the same constant-central-footprint shortcut is retained.
"""
def rgb_fetch_path(source: str) -> str:
    start=source.index(' void FsrEasuF(')
    stop=source.index('\n#endif',start)
    body=source[start:stop]
    a=body.index('  AF2 p0=fp*')
    b=body.index('  // Simplest multi-channel approximate luma',a)
    # Retain the AMD math after its gather group verbatim.
    loads='''  // Exact-size input: fetch RGB once per EASU tap rather than
  // gathering the same four coordinates separately for R, G and B.
  ivec2 base=ivec2(fp),hi=ivec2(params.viewportSize.xy)-1;
  AF3 f=texelFetch(inputImage,clamp(base,ivec2(0),hi),0).rgb;
  AF3 g=texelFetch(inputImage,clamp(base+ivec2(1,0),ivec2(0),hi),0).rgb;
  AF3 j=texelFetch(inputImage,clamp(base+ivec2(0,1),ivec2(0),hi),0).rgb;
  AF3 k=texelFetch(inputImage,clamp(base+ivec2(1,1),ivec2(0),hi),0).rgb;
  // AMD's final min/max deringing clamp fixes this result exactly.
  if(all(equal(f,g))&&all(equal(f,j))&&all(equal(f,k))){pix=f;return;}
  AF3 b=texelFetch(inputImage,clamp(base+ivec2(0,-1),ivec2(0),hi),0).rgb;
  AF3 c=texelFetch(inputImage,clamp(base+ivec2(1,-1),ivec2(0),hi),0).rgb;
  AF3 e=texelFetch(inputImage,clamp(base+ivec2(-1,0),ivec2(0),hi),0).rgb;
  AF3 h=texelFetch(inputImage,clamp(base+ivec2(2,0),ivec2(0),hi),0).rgb;
  AF3 i=texelFetch(inputImage,clamp(base+ivec2(-1,1),ivec2(0),hi),0).rgb;
  AF3 l=texelFetch(inputImage,clamp(base+ivec2(2,1),ivec2(0),hi),0).rgb;
  AF3 n=texelFetch(inputImage,clamp(base+ivec2(0,2),ivec2(0),hi),0).rgb;
  AF3 o=texelFetch(inputImage,clamp(base+ivec2(1,2),ivec2(0),hi),0).rgb;
  AF4 bczzR=AF4(b.r,c.r,0,0),bczzG=AF4(b.g,c.g,0,0),bczzB=AF4(b.b,c.b,0,0);
  AF4 ijfeR=AF4(i.r,j.r,f.r,e.r),ijfeG=AF4(i.g,j.g,f.g,e.g),ijfeB=AF4(i.b,j.b,f.b,e.b);
  AF4 klhgR=AF4(k.r,l.r,h.r,g.r),klhgG=AF4(k.g,l.g,h.g,g.g),klhgB=AF4(k.b,l.b,h.b,g.b);
  AF4 zzonR=AF4(0,0,o.r,n.r),zzonG=AF4(0,0,o.g,n.g),zzonB=AF4(0,0,o.b,n.b);
//------------------------------------------------------------------------------------------------------------------------------
'''
    return source[:start]+body[:a]+loads+body[b:]+source[stop:]
