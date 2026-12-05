"""Adapt Xenos 32-bit integer fetches to deko3d's conversion descriptors."""
def patch_integer_vertices(text):
    old='''      if (!entrada_entera) {
        return false;
      }
      tamano = formato == 33 ? DkVtxAttribSize_1x32 : formato == 34 ? DkVtxAttribSize_2x32 : DkVtxAttribSize_4x32;
      tipo = con_signo ? DkVtxAttribType_Sint : DkVtxAttribType_Uint;'''
    new='''      // Float shader inputs require scaled/normalized integer conversion,
      // just like the existing8/16-bit paths. Integer inputs retain raw ints.
      tamano = formato == 33 ? DkVtxAttribSize_1x32 : formato == 34 ? DkVtxAttribSize_2x32 : DkVtxAttribSize_4x32;
      tipo = normal;'''
    assert text.count(old)==1
    text=text.replace(old,new,1)
    fixture='''
bool VerifyUfc3IntegerVertexFormats() {
  constexpr DkVtxAttribSize sizes[]={DkVtxAttribSize_1x32,DkVtxAttribSize_2x32,DkVtxAttribSize_4x32};
  constexpr DkVtxAttribType types[]={DkVtxAttribType_Unorm,DkVtxAttribType_Uscaled,
    DkVtxAttribType_Snorm,DkVtxAttribType_Sscaled,DkVtxAttribType_Uint,DkVtxAttribType_Uint,
    DkVtxAttribType_Sint,DkVtxAttribType_Sint};
  bool okay=true;
  for(unsigned format=33;format<=35;++format)for(unsigned bits=0;bits<8;++bits){
    DkVtxAttribSize size{};DkVtxAttribType type{};bool packed=true;
    const bool valid=AtributoDe(format,bits&4,bits&2,bits&1,size,type,packed);
    okay=(valid&&size==sizes[format-33]&&type==types[bits]&&!packed)&&okay;
  }
  for(unsigned format:{0u,63u}){
    DkVtxAttribSize size{};DkVtxAttribType type{};bool packed=true;
    okay=!AtributoDe(format,false,false,false,size,type,packed)&&okay;
  }
  REXLOG_INFO("Xenos32-bit integer vertex fetch / float and integer inputs / normalized and scaled / signed and unsigned / unknown rejection: {} (26 cases)",okay?"PASS":"FAIL");
  return okay;
}

'''
    anchor='}  // namespace\n'
    assert anchor in text
    return text.replace(anchor,anchor+fixture,1)
