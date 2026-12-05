inline constexpr const char* kFsrRcasSource=R"FSR( uint AU1_AH1_AF1_x(float a){return packHalf2x16(vec2(a,0.0));}
 float AF1_x(float a){return float(a);}
 vec2 AF2_x(float a){return vec2(a,a);}
 vec3 AF3_x(float a){return vec3(a,a,a);}
 vec4 AF4_x(float a){return vec4(a,a,a,a);}
 uint AU1_x(uint a){return uint(a);}
 uvec2 AU2_x(uint a){return uvec2(a,a);}
 uvec3 AU3_x(uint a){return uvec3(a,a,a);}
 uvec4 AU4_x(uint a){return uvec4(a,a,a,a);}
 uint AAbsSU1(uint a){return uint(abs(int(a)));}
 uvec2 AAbsSU2(uvec2 a){return uvec2(abs(ivec2(a)));}
 uvec3 AAbsSU3(uvec3 a){return uvec3(abs(ivec3(a)));}
 uvec4 AAbsSU4(uvec4 a){return uvec4(abs(ivec4(a)));}
 uint ABfe(uint src,uint off,uint bits){return bitfieldExtract(src,int(off),int(bits));}
 uint ABfi(uint src,uint ins,uint mask){return (ins&mask)|(src&(~mask));}
 uint ABfiM(uint src,uint ins,uint bits){return bitfieldInsert(src,ins,0,int(bits));}
 float AClampF1(float x,float n,float m){return clamp(x,n,m);}
 vec2 AClampF2(vec2 x,vec2 n,vec2 m){return clamp(x,n,m);}
 vec3 AClampF3(vec3 x,vec3 n,vec3 m){return clamp(x,n,m);}
 vec4 AClampF4(vec4 x,vec4 n,vec4 m){return clamp(x,n,m);}
 float AFractF1(float x){return fract(x);}
 vec2 AFractF2(vec2 x){return fract(x);}
 vec3 AFractF3(vec3 x){return fract(x);}
 vec4 AFractF4(vec4 x){return fract(x);}
 float ALerpF1(float x,float y,float a){return mix(x,y,a);}
 vec2 ALerpF2(vec2 x,vec2 y,vec2 a){return mix(x,y,a);}
 vec3 ALerpF3(vec3 x,vec3 y,vec3 a){return mix(x,y,a);}
 vec4 ALerpF4(vec4 x,vec4 y,vec4 a){return mix(x,y,a);}
 float AMax3F1(float x,float y,float z){return max(x,max(y,z));}
 vec2 AMax3F2(vec2 x,vec2 y,vec2 z){return max(x,max(y,z));}
 vec3 AMax3F3(vec3 x,vec3 y,vec3 z){return max(x,max(y,z));}
 vec4 AMax3F4(vec4 x,vec4 y,vec4 z){return max(x,max(y,z));}
 uint AMax3SU1(uint x,uint y,uint z){return uint(max(int(x),max(int(y),int(z))));}
 uvec2 AMax3SU2(uvec2 x,uvec2 y,uvec2 z){return uvec2(max(ivec2(x),max(ivec2(y),ivec2(z))));}
 uvec3 AMax3SU3(uvec3 x,uvec3 y,uvec3 z){return uvec3(max(ivec3(x),max(ivec3(y),ivec3(z))));}
 uvec4 AMax3SU4(uvec4 x,uvec4 y,uvec4 z){return uvec4(max(ivec4(x),max(ivec4(y),ivec4(z))));}
 uint AMax3U1(uint x,uint y,uint z){return max(x,max(y,z));}
 uvec2 AMax3U2(uvec2 x,uvec2 y,uvec2 z){return max(x,max(y,z));}
 uvec3 AMax3U3(uvec3 x,uvec3 y,uvec3 z){return max(x,max(y,z));}
 uvec4 AMax3U4(uvec4 x,uvec4 y,uvec4 z){return max(x,max(y,z));}
 uint AMaxSU1(uint a,uint b){return uint(max(int(a),int(b)));}
 uvec2 AMaxSU2(uvec2 a,uvec2 b){return uvec2(max(ivec2(a),ivec2(b)));}
 uvec3 AMaxSU3(uvec3 a,uvec3 b){return uvec3(max(ivec3(a),ivec3(b)));}
 uvec4 AMaxSU4(uvec4 a,uvec4 b){return uvec4(max(ivec4(a),ivec4(b)));}
 float AMed3F1(float x,float y,float z){return max(min(x,y),min(max(x,y),z));}
 vec2 AMed3F2(vec2 x,vec2 y,vec2 z){return max(min(x,y),min(max(x,y),z));}
 vec3 AMed3F3(vec3 x,vec3 y,vec3 z){return max(min(x,y),min(max(x,y),z));}
 vec4 AMed3F4(vec4 x,vec4 y,vec4 z){return max(min(x,y),min(max(x,y),z));}
 float AMin3F1(float x,float y,float z){return min(x,min(y,z));}
 vec2 AMin3F2(vec2 x,vec2 y,vec2 z){return min(x,min(y,z));}
 vec3 AMin3F3(vec3 x,vec3 y,vec3 z){return min(x,min(y,z));}
 vec4 AMin3F4(vec4 x,vec4 y,vec4 z){return min(x,min(y,z));}
 uint AMin3SU1(uint x,uint y,uint z){return uint(min(int(x),min(int(y),int(z))));}
 uvec2 AMin3SU2(uvec2 x,uvec2 y,uvec2 z){return uvec2(min(ivec2(x),min(ivec2(y),ivec2(z))));}
 uvec3 AMin3SU3(uvec3 x,uvec3 y,uvec3 z){return uvec3(min(ivec3(x),min(ivec3(y),ivec3(z))));}
 uvec4 AMin3SU4(uvec4 x,uvec4 y,uvec4 z){return uvec4(min(ivec4(x),min(ivec4(y),ivec4(z))));}
 uint AMin3U1(uint x,uint y,uint z){return min(x,min(y,z));}
 uvec2 AMin3U2(uvec2 x,uvec2 y,uvec2 z){return min(x,min(y,z));}
 uvec3 AMin3U3(uvec3 x,uvec3 y,uvec3 z){return min(x,min(y,z));}
 uvec4 AMin3U4(uvec4 x,uvec4 y,uvec4 z){return min(x,min(y,z));}
 uint AMinSU1(uint a,uint b){return uint(min(int(a),int(b)));}
 uvec2 AMinSU2(uvec2 a,uvec2 b){return uvec2(min(ivec2(a),ivec2(b)));}
 uvec3 AMinSU3(uvec3 a,uvec3 b){return uvec3(min(ivec3(a),ivec3(b)));}
 uvec4 AMinSU4(uvec4 a,uvec4 b){return uvec4(min(ivec4(a),ivec4(b)));}
 float ANCosF1(float x){return cos(x*AF1_x(float(6.28318530718)));}
 vec2 ANCosF2(vec2 x){return cos(x*AF2_x(float(6.28318530718)));}
 vec3 ANCosF3(vec3 x){return cos(x*AF3_x(float(6.28318530718)));}
 vec4 ANCosF4(vec4 x){return cos(x*AF4_x(float(6.28318530718)));}
 float ANSinF1(float x){return sin(x*AF1_x(float(6.28318530718)));}
 vec2 ANSinF2(vec2 x){return sin(x*AF2_x(float(6.28318530718)));}
 vec3 ANSinF3(vec3 x){return sin(x*AF3_x(float(6.28318530718)));}
 vec4 ANSinF4(vec4 x){return sin(x*AF4_x(float(6.28318530718)));}
 float ARcpF1(float x){return AF1_x(float(1.0))/x;}
 vec2 ARcpF2(vec2 x){return AF2_x(float(1.0))/x;}
 vec3 ARcpF3(vec3 x){return AF3_x(float(1.0))/x;}
 vec4 ARcpF4(vec4 x){return AF4_x(float(1.0))/x;}
 float ARsqF1(float x){return AF1_x(float(1.0))/sqrt(x);}
 vec2 ARsqF2(vec2 x){return AF2_x(float(1.0))/sqrt(x);}
 vec3 ARsqF3(vec3 x){return AF3_x(float(1.0))/sqrt(x);}
 vec4 ARsqF4(vec4 x){return AF4_x(float(1.0))/sqrt(x);}
 float ASatF1(float x){return clamp(x,AF1_x(float(0.0)),AF1_x(float(1.0)));}
 vec2 ASatF2(vec2 x){return clamp(x,AF2_x(float(0.0)),AF2_x(float(1.0)));}
 vec3 ASatF3(vec3 x){return clamp(x,AF3_x(float(0.0)),AF3_x(float(1.0)));}
 vec4 ASatF4(vec4 x){return clamp(x,AF4_x(float(0.0)),AF4_x(float(1.0)));}
 uint AShrSU1(uint a,uint b){return uint(int(a)>>int(b));}
 uvec2 AShrSU2(uvec2 a,uvec2 b){return uvec2(ivec2(a)>>ivec2(b));}
 uvec3 AShrSU3(uvec3 a,uvec3 b){return uvec3(ivec3(a)>>ivec3(b));}
 uvec4 AShrSU4(uvec4 a,uvec4 b){return uvec4(ivec4(a)>>ivec4(b));}
 float ACpySgnF1(float d,float s){return uintBitsToFloat(uint(floatBitsToUint(float(d))|(floatBitsToUint(float(s))&AU1_x(uint(0x80000000u)))));}
 vec2 ACpySgnF2(vec2 d,vec2 s){return uintBitsToFloat(uvec2(floatBitsToUint(vec2(d))|(floatBitsToUint(vec2(s))&AU2_x(uint(0x80000000u)))));}
 vec3 ACpySgnF3(vec3 d,vec3 s){return uintBitsToFloat(uvec3(floatBitsToUint(vec3(d))|(floatBitsToUint(vec3(s))&AU3_x(uint(0x80000000u)))));}
 vec4 ACpySgnF4(vec4 d,vec4 s){return uintBitsToFloat(uvec4(floatBitsToUint(vec4(d))|(floatBitsToUint(vec4(s))&AU4_x(uint(0x80000000u)))));}
 float ASignedF1(float m){return ASatF1(m*AF1_x(float(uintBitsToFloat(uint(0xff800000u)))));}
 vec2 ASignedF2(vec2 m){return ASatF2(m*AF2_x(float(uintBitsToFloat(uint(0xff800000u)))));}
 vec3 ASignedF3(vec3 m){return ASatF3(m*AF3_x(float(uintBitsToFloat(uint(0xff800000u)))));}
 vec4 ASignedF4(vec4 m){return ASatF4(m*AF4_x(float(uintBitsToFloat(uint(0xff800000u)))));}
 float AGtZeroF1(float m){return ASatF1(m*AF1_x(float(uintBitsToFloat(uint(0x7f800000u)))));}
 vec2 AGtZeroF2(vec2 m){return ASatF2(m*AF2_x(float(uintBitsToFloat(uint(0x7f800000u)))));}
 vec3 AGtZeroF3(vec3 m){return ASatF3(m*AF3_x(float(uintBitsToFloat(uint(0x7f800000u)))));}
 vec4 AGtZeroF4(vec4 m){return ASatF4(m*AF4_x(float(uintBitsToFloat(uint(0x7f800000u)))));}
 uint AFisToU1(uint x){return x^(( AShrSU1(x,AU1_x(uint(31))))|AU1_x(uint(0x80000000)));}
 uint AFisFromU1(uint x){return x^((~AShrSU1(x,AU1_x(uint(31))))|AU1_x(uint(0x80000000)));}
 uint AFisToHiU1(uint x){return x^(( AShrSU1(x,AU1_x(uint(15))))|AU1_x(uint(0x80000000)));}
 uint AFisFromHiU1(uint x){return x^((~AShrSU1(x,AU1_x(uint(15))))|AU1_x(uint(0x80000000)));}
  uint ABuc0ToU1(uint d,float i){return (d&0xffffff00u)|((min(uint(i),255u) )&(0x000000ffu));}
  uint ABuc1ToU1(uint d,float i){return (d&0xffff00ffu)|((min(uint(i),255u)<< 8)&(0x0000ff00u));}
  uint ABuc2ToU1(uint d,float i){return (d&0xff00ffffu)|((min(uint(i),255u)<<16)&(0x00ff0000u));}
  uint ABuc3ToU1(uint d,float i){return (d&0x00ffffffu)|((min(uint(i),255u)<<24)&(0xff000000u));}
  float ABuc0FromU1(uint i){return float((i )&255u);}
  float ABuc1FromU1(uint i){return float((i>> 8)&255u);}
  float ABuc2FromU1(uint i){return float((i>>16)&255u);}
  float ABuc3FromU1(uint i){return float((i>>24)&255u);}
  uint ABsc0ToU1(uint d,float i){return (d&0xffffff00u)|((min(uint(i+128.0),255u) )&(0x000000ffu));}
  uint ABsc1ToU1(uint d,float i){return (d&0xffff00ffu)|((min(uint(i+128.0),255u)<< 8)&(0x0000ff00u));}
  uint ABsc2ToU1(uint d,float i){return (d&0xff00ffffu)|((min(uint(i+128.0),255u)<<16)&(0x00ff0000u));}
  uint ABsc3ToU1(uint d,float i){return (d&0x00ffffffu)|((min(uint(i+128.0),255u)<<24)&(0xff000000u));}
  uint ABsc0ToZbU1(uint d,float i){return ((d&0xffffff00u)|((min(uint(trunc(i)+128.0),255u) )&(0x000000ffu)))^0x00000080u;}
  uint ABsc1ToZbU1(uint d,float i){return ((d&0xffff00ffu)|((min(uint(trunc(i)+128.0),255u)<< 8)&(0x0000ff00u)))^0x00008000u;}
  uint ABsc2ToZbU1(uint d,float i){return ((d&0xff00ffffu)|((min(uint(trunc(i)+128.0),255u)<<16)&(0x00ff0000u)))^0x00800000u;}
  uint ABsc3ToZbU1(uint d,float i){return ((d&0x00ffffffu)|((min(uint(trunc(i)+128.0),255u)<<24)&(0xff000000u)))^0x80000000u;}
  float ABsc0FromU1(uint i){return float((i )&255u)-128.0;}
  float ABsc1FromU1(uint i){return float((i>> 8)&255u)-128.0;}
  float ABsc2FromU1(uint i){return float((i>>16)&255u)-128.0;}
  float ABsc3FromU1(uint i){return float((i>>24)&255u)-128.0;}
  float ABsc0FromZbU1(uint i){return float(((i )&255u)^0x80u)-128.0;}
  float ABsc1FromZbU1(uint i){return float(((i>> 8)&255u)^0x80u)-128.0;}
  float ABsc2FromZbU1(uint i){return float(((i>>16)&255u)^0x80u)-128.0;}
  float ABsc3FromZbU1(uint i){return float(((i>>24)&255u)^0x80u)-128.0;}
 float APrxLoSqrtF1(float a){return uintBitsToFloat(uint((floatBitsToUint(float(a))>>AU1_x(uint(1)))+AU1_x(uint(0x1fbc4639))));}
 float APrxLoRcpF1(float a){return uintBitsToFloat(uint(AU1_x(uint(0x7ef07ebb))-floatBitsToUint(float(a))));}
 float APrxMedRcpF1(float a){float b=uintBitsToFloat(uint(AU1_x(uint(0x7ef19fff))-floatBitsToUint(float(a))));return b*(-b*a+AF1_x(float(2.0)));}
 float APrxLoRsqF1(float a){return uintBitsToFloat(uint(AU1_x(uint(0x5f347d74))-(floatBitsToUint(float(a))>>AU1_x(uint(1)))));}
 vec2 APrxLoSqrtF2(vec2 a){return uintBitsToFloat(uvec2((floatBitsToUint(vec2(a))>>AU2_x(uint(1)))+AU2_x(uint(0x1fbc4639))));}
 vec2 APrxLoRcpF2(vec2 a){return uintBitsToFloat(uvec2(AU2_x(uint(0x7ef07ebb))-floatBitsToUint(vec2(a))));}
 vec2 APrxMedRcpF2(vec2 a){vec2 b=uintBitsToFloat(uvec2(AU2_x(uint(0x7ef19fff))-floatBitsToUint(vec2(a))));return b*(-b*a+AF2_x(float(2.0)));}
 vec2 APrxLoRsqF2(vec2 a){return uintBitsToFloat(uvec2(AU2_x(uint(0x5f347d74))-(floatBitsToUint(vec2(a))>>AU2_x(uint(1)))));}
 vec3 APrxLoSqrtF3(vec3 a){return uintBitsToFloat(uvec3((floatBitsToUint(vec3(a))>>AU3_x(uint(1)))+AU3_x(uint(0x1fbc4639))));}
 vec3 APrxLoRcpF3(vec3 a){return uintBitsToFloat(uvec3(AU3_x(uint(0x7ef07ebb))-floatBitsToUint(vec3(a))));}
 vec3 APrxMedRcpF3(vec3 a){vec3 b=uintBitsToFloat(uvec3(AU3_x(uint(0x7ef19fff))-floatBitsToUint(vec3(a))));return b*(-b*a+AF3_x(float(2.0)));}
 vec3 APrxLoRsqF3(vec3 a){return uintBitsToFloat(uvec3(AU3_x(uint(0x5f347d74))-(floatBitsToUint(vec3(a))>>AU3_x(uint(1)))));}
 vec4 APrxLoSqrtF4(vec4 a){return uintBitsToFloat(uvec4((floatBitsToUint(vec4(a))>>AU4_x(uint(1)))+AU4_x(uint(0x1fbc4639))));}
 vec4 APrxLoRcpF4(vec4 a){return uintBitsToFloat(uvec4(AU4_x(uint(0x7ef07ebb))-floatBitsToUint(vec4(a))));}
 vec4 APrxMedRcpF4(vec4 a){vec4 b=uintBitsToFloat(uvec4(AU4_x(uint(0x7ef19fff))-floatBitsToUint(vec4(a))));return b*(-b*a+AF4_x(float(2.0)));}
 vec4 APrxLoRsqF4(vec4 a){return uintBitsToFloat(uvec4(AU4_x(uint(0x5f347d74))-(floatBitsToUint(vec4(a))>>AU4_x(uint(1)))));}
 float Quart(float a) { a = a * a; return a * a;}
 float Oct(float a) { a = a * a; a = a * a; return a * a; }
 vec2 Quart(vec2 a) { a = a * a; return a * a; }
 vec2 Oct(vec2 a) { a = a * a; a = a * a; return a * a; }
 vec3 Quart(vec3 a) { a = a * a; return a * a; }
 vec3 Oct(vec3 a) { a = a * a; a = a * a; return a * a; }
 vec4 Quart(vec4 a) { a = a * a; return a * a; }
 vec4 Oct(vec4 a) { a = a * a; a = a * a; return a * a; }
 float APrxPQToGamma2(float a) { return Quart(a); }
 float APrxPQToLinear(float a) { return Oct(a); }
 float APrxLoGamma2ToPQ(float a) { return uintBitsToFloat(uint((floatBitsToUint(float(a)) >> AU1_x(uint(2))) + AU1_x(uint(0x2F9A4E46)))); }
 float APrxMedGamma2ToPQ(float a) { float b = uintBitsToFloat(uint((floatBitsToUint(float(a)) >> AU1_x(uint(2))) + AU1_x(uint(0x2F9A4E46)))); float b4 = Quart(b); return b - b * (b4 - a) / (AF1_x(float(4.0)) * b4); }
 float APrxHighGamma2ToPQ(float a) { return sqrt(sqrt(a)); }
 float APrxLoLinearToPQ(float a) { return uintBitsToFloat(uint((floatBitsToUint(float(a)) >> AU1_x(uint(3))) + AU1_x(uint(0x378D8723)))); }
 float APrxMedLinearToPQ(float a) { float b = uintBitsToFloat(uint((floatBitsToUint(float(a)) >> AU1_x(uint(3))) + AU1_x(uint(0x378D8723)))); float b8 = Oct(b); return b - b * (b8 - a) / (AF1_x(float(8.0)) * b8); }
 float APrxHighLinearToPQ(float a) { return sqrt(sqrt(sqrt(a))); }
 vec2 APrxPQToGamma2(vec2 a) { return Quart(a); }
 vec2 APrxPQToLinear(vec2 a) { return Oct(a); }
 vec2 APrxLoGamma2ToPQ(vec2 a) { return uintBitsToFloat(uvec2((floatBitsToUint(vec2(a)) >> AU2_x(uint(2))) + AU2_x(uint(0x2F9A4E46)))); }
 vec2 APrxMedGamma2ToPQ(vec2 a) { vec2 b = uintBitsToFloat(uvec2((floatBitsToUint(vec2(a)) >> AU2_x(uint(2))) + AU2_x(uint(0x2F9A4E46)))); vec2 b4 = Quart(b); return b - b * (b4 - a) / (AF1_x(float(4.0)) * b4); }
 vec2 APrxHighGamma2ToPQ(vec2 a) { return sqrt(sqrt(a)); }
 vec2 APrxLoLinearToPQ(vec2 a) { return uintBitsToFloat(uvec2((floatBitsToUint(vec2(a)) >> AU2_x(uint(3))) + AU2_x(uint(0x378D8723)))); }
 vec2 APrxMedLinearToPQ(vec2 a) { vec2 b = uintBitsToFloat(uvec2((floatBitsToUint(vec2(a)) >> AU2_x(uint(3))) + AU2_x(uint(0x378D8723)))); vec2 b8 = Oct(b); return b - b * (b8 - a) / (AF1_x(float(8.0)) * b8); }
 vec2 APrxHighLinearToPQ(vec2 a) { return sqrt(sqrt(sqrt(a))); }
 vec3 APrxPQToGamma2(vec3 a) { return Quart(a); }
 vec3 APrxPQToLinear(vec3 a) { return Oct(a); }
 vec3 APrxLoGamma2ToPQ(vec3 a) { return uintBitsToFloat(uvec3((floatBitsToUint(vec3(a)) >> AU3_x(uint(2))) + AU3_x(uint(0x2F9A4E46)))); }
 vec3 APrxMedGamma2ToPQ(vec3 a) { vec3 b = uintBitsToFloat(uvec3((floatBitsToUint(vec3(a)) >> AU3_x(uint(2))) + AU3_x(uint(0x2F9A4E46)))); vec3 b4 = Quart(b); return b - b * (b4 - a) / (AF1_x(float(4.0)) * b4); }
 vec3 APrxHighGamma2ToPQ(vec3 a) { return sqrt(sqrt(a)); }
 vec3 APrxLoLinearToPQ(vec3 a) { return uintBitsToFloat(uvec3((floatBitsToUint(vec3(a)) >> AU3_x(uint(3))) + AU3_x(uint(0x378D8723)))); }
 vec3 APrxMedLinearToPQ(vec3 a) { vec3 b = uintBitsToFloat(uvec3((floatBitsToUint(vec3(a)) >> AU3_x(uint(3))) + AU3_x(uint(0x378D8723)))); vec3 b8 = Oct(b); return b - b * (b8 - a) / (AF1_x(float(8.0)) * b8); }
 vec3 APrxHighLinearToPQ(vec3 a) { return sqrt(sqrt(sqrt(a))); }
 vec4 APrxPQToGamma2(vec4 a) { return Quart(a); }
 vec4 APrxPQToLinear(vec4 a) { return Oct(a); }
 vec4 APrxLoGamma2ToPQ(vec4 a) { return uintBitsToFloat(uvec4((floatBitsToUint(vec4(a)) >> AU4_x(uint(2))) + AU4_x(uint(0x2F9A4E46)))); }
 vec4 APrxMedGamma2ToPQ(vec4 a) { vec4 b = uintBitsToFloat(uvec4((floatBitsToUint(vec4(a)) >> AU4_x(uint(2))) + AU4_x(uint(0x2F9A4E46)))); vec4 b4 = Quart(b); return b - b * (b4 - a) / (AF1_x(float(4.0)) * b4); }
 vec4 APrxHighGamma2ToPQ(vec4 a) { return sqrt(sqrt(a)); }
 vec4 APrxLoLinearToPQ(vec4 a) { return uintBitsToFloat(uvec4((floatBitsToUint(vec4(a)) >> AU4_x(uint(3))) + AU4_x(uint(0x378D8723)))); }
 vec4 APrxMedLinearToPQ(vec4 a) { vec4 b = uintBitsToFloat(uvec4((floatBitsToUint(vec4(a)) >> AU4_x(uint(3))) + AU4_x(uint(0x378D8723)))); vec4 b8 = Oct(b); return b - b * (b8 - a) / (AF1_x(float(8.0)) * b8); }
 vec4 APrxHighLinearToPQ(vec4 a) { return sqrt(sqrt(sqrt(a))); }
  float APSinF1(float x){return x*abs(x)-x;}
  vec2 APSinF2(vec2 x){return x*abs(x)-x;}
  float APCosF1(float x){x=AFractF1(x*AF1_x(float(0.5))+AF1_x(float(0.75)));x=x*AF1_x(float(2.0))-AF1_x(float(1.0));return APSinF1(x);}
  vec2 APCosF2(vec2 x){x=AFractF2(x*AF2_x(float(0.5))+AF2_x(float(0.75)));x=x*AF2_x(float(2.0))-AF2_x(float(1.0));return APSinF2(x);}
  vec2 APSinCosF1(float x){float y=AFractF1(x*AF1_x(float(0.5))+AF1_x(float(0.75)));y=y*AF1_x(float(2.0))-AF1_x(float(1.0));return APSinF2(vec2(x,y));}
  uint AZolAndU1(uint x,uint y){return min(x,y);}
  uvec2 AZolAndU2(uvec2 x,uvec2 y){return min(x,y);}
  uvec3 AZolAndU3(uvec3 x,uvec3 y){return min(x,y);}
  uvec4 AZolAndU4(uvec4 x,uvec4 y){return min(x,y);}
  uint AZolNotU1(uint x){return x^AU1_x(uint(1));}
  uvec2 AZolNotU2(uvec2 x){return x^AU2_x(uint(1));}
  uvec3 AZolNotU3(uvec3 x){return x^AU3_x(uint(1));}
  uvec4 AZolNotU4(uvec4 x){return x^AU4_x(uint(1));}
  uint AZolOrU1(uint x,uint y){return max(x,y);}
  uvec2 AZolOrU2(uvec2 x,uvec2 y){return max(x,y);}
  uvec3 AZolOrU3(uvec3 x,uvec3 y){return max(x,y);}
  uvec4 AZolOrU4(uvec4 x,uvec4 y){return max(x,y);}
  uint AZolF1ToU1(float x){return uint(x);}
  uvec2 AZolF2ToU2(vec2 x){return uvec2(x);}
  uvec3 AZolF3ToU3(vec3 x){return uvec3(x);}
  uvec4 AZolF4ToU4(vec4 x){return uvec4(x);}
  uint AZolNotF1ToU1(float x){return uint(AF1_x(float(1.0))-x);}
  uvec2 AZolNotF2ToU2(vec2 x){return uvec2(AF2_x(float(1.0))-x);}
  uvec3 AZolNotF3ToU3(vec3 x){return uvec3(AF3_x(float(1.0))-x);}
  uvec4 AZolNotF4ToU4(vec4 x){return uvec4(AF4_x(float(1.0))-x);}
  float AZolU1ToF1(uint x){return float(x);}
  vec2 AZolU2ToF2(uvec2 x){return vec2(x);}
  vec3 AZolU3ToF3(uvec3 x){return vec3(x);}
  vec4 AZolU4ToF4(uvec4 x){return vec4(x);}
  float AZolAndF1(float x,float y){return min(x,y);}
  vec2 AZolAndF2(vec2 x,vec2 y){return min(x,y);}
  vec3 AZolAndF3(vec3 x,vec3 y){return min(x,y);}
  vec4 AZolAndF4(vec4 x,vec4 y){return min(x,y);}
  float ASolAndNotF1(float x,float y){return (-x)*y+AF1_x(float(1.0));}
  vec2 ASolAndNotF2(vec2 x,vec2 y){return (-x)*y+AF2_x(float(1.0));}
  vec3 ASolAndNotF3(vec3 x,vec3 y){return (-x)*y+AF3_x(float(1.0));}
  vec4 ASolAndNotF4(vec4 x,vec4 y){return (-x)*y+AF4_x(float(1.0));}
  float AZolAndOrF1(float x,float y,float z){return ASatF1(x*y+z);}
  vec2 AZolAndOrF2(vec2 x,vec2 y,vec2 z){return ASatF2(x*y+z);}
  vec3 AZolAndOrF3(vec3 x,vec3 y,vec3 z){return ASatF3(x*y+z);}
  vec4 AZolAndOrF4(vec4 x,vec4 y,vec4 z){return ASatF4(x*y+z);}
  float AZolGtZeroF1(float x){return ASatF1(x*AF1_x(float(uintBitsToFloat(uint(0x7f800000u)))));}
  vec2 AZolGtZeroF2(vec2 x){return ASatF2(x*AF2_x(float(uintBitsToFloat(uint(0x7f800000u)))));}
  vec3 AZolGtZeroF3(vec3 x){return ASatF3(x*AF3_x(float(uintBitsToFloat(uint(0x7f800000u)))));}
  vec4 AZolGtZeroF4(vec4 x){return ASatF4(x*AF4_x(float(uintBitsToFloat(uint(0x7f800000u)))));}
  float AZolNotF1(float x){return AF1_x(float(1.0))-x;}
  vec2 AZolNotF2(vec2 x){return AF2_x(float(1.0))-x;}
  vec3 AZolNotF3(vec3 x){return AF3_x(float(1.0))-x;}
  vec4 AZolNotF4(vec4 x){return AF4_x(float(1.0))-x;}
  float AZolOrF1(float x,float y){return max(x,y);}
  vec2 AZolOrF2(vec2 x,vec2 y){return max(x,y);}
  vec3 AZolOrF3(vec3 x,vec3 y){return max(x,y);}
  vec4 AZolOrF4(vec4 x,vec4 y){return max(x,y);}
  float AZolSelF1(float x,float y,float z){float r=(-x)*z+z;return x*y+r;}
  vec2 AZolSelF2(vec2 x,vec2 y,vec2 z){vec2 r=(-x)*z+z;return x*y+r;}
  vec3 AZolSelF3(vec3 x,vec3 y,vec3 z){vec3 r=(-x)*z+z;return x*y+r;}
  vec4 AZolSelF4(vec4 x,vec4 y,vec4 z){vec4 r=(-x)*z+z;return x*y+r;}
  float AZolSignedF1(float x){return ASatF1(x*AF1_x(float(uintBitsToFloat(uint(0xff800000u)))));}
  vec2 AZolSignedF2(vec2 x){return ASatF2(x*AF2_x(float(uintBitsToFloat(uint(0xff800000u)))));}
  vec3 AZolSignedF3(vec3 x){return ASatF3(x*AF3_x(float(uintBitsToFloat(uint(0xff800000u)))));}
  vec4 AZolSignedF4(vec4 x){return ASatF4(x*AF4_x(float(uintBitsToFloat(uint(0xff800000u)))));}
  float AZolZeroPassF1(float x,float y){return uintBitsToFloat(uint((floatBitsToUint(float(x))!=AU1_x(uint(0)))?AU1_x(uint(0)):floatBitsToUint(float(y))));}
  vec2 AZolZeroPassF2(vec2 x,vec2 y){return uintBitsToFloat(uvec2((floatBitsToUint(vec2(x))!=AU2_x(uint(0)))?AU2_x(uint(0)):floatBitsToUint(vec2(y))));}
  vec3 AZolZeroPassF3(vec3 x,vec3 y){return uintBitsToFloat(uvec3((floatBitsToUint(vec3(x))!=AU3_x(uint(0)))?AU3_x(uint(0)):floatBitsToUint(vec3(y))));}
  vec4 AZolZeroPassF4(vec4 x,vec4 y){return uintBitsToFloat(uvec4((floatBitsToUint(vec4(x))!=AU4_x(uint(0)))?AU4_x(uint(0)):floatBitsToUint(vec4(y))));}
  float ATo709F1(float c){vec3 j=vec3(0.018*4.5,4.5,0.45);vec2 k=vec2(1.099,-0.099);
   return clamp(j.x ,c*j.y ,pow(c,j.z )*k.x +k.y );}
  vec2 ATo709F2(vec2 c){vec3 j=vec3(0.018*4.5,4.5,0.45);vec2 k=vec2(1.099,-0.099);
   return clamp(j.xx ,c*j.yy ,pow(c,j.zz )*k.xx +k.yy );}
  vec3 ATo709F3(vec3 c){vec3 j=vec3(0.018*4.5,4.5,0.45);vec2 k=vec2(1.099,-0.099);
   return clamp(j.xxx,c*j.yyy,pow(c,j.zzz)*k.xxx+k.yyy);}
  float AToGammaF1(float c,float rcpX){return pow(c,AF1_x(float(rcpX)));}
  vec2 AToGammaF2(vec2 c,float rcpX){return pow(c,AF2_x(float(rcpX)));}
  vec3 AToGammaF3(vec3 c,float rcpX){return pow(c,AF3_x(float(rcpX)));}
  float AToPqF1(float x){float p=pow(x,AF1_x(float(0.159302)));
   return pow((AF1_x(float(0.835938))+AF1_x(float(18.8516))*p)/(AF1_x(float(1.0))+AF1_x(float(18.6875))*p),AF1_x(float(78.8438)));}
  vec2 AToPqF1(vec2 x){vec2 p=pow(x,AF2_x(float(0.159302)));
   return pow((AF2_x(float(0.835938))+AF2_x(float(18.8516))*p)/(AF2_x(float(1.0))+AF2_x(float(18.6875))*p),AF2_x(float(78.8438)));}
  vec3 AToPqF1(vec3 x){vec3 p=pow(x,AF3_x(float(0.159302)));
   return pow((AF3_x(float(0.835938))+AF3_x(float(18.8516))*p)/(AF3_x(float(1.0))+AF3_x(float(18.6875))*p),AF3_x(float(78.8438)));}
  float AToSrgbF1(float c){vec3 j=vec3(0.0031308*12.92,12.92,1.0/2.4);vec2 k=vec2(1.055,-0.055);
   return clamp(j.x ,c*j.y ,pow(c,j.z )*k.x +k.y );}
  vec2 AToSrgbF2(vec2 c){vec3 j=vec3(0.0031308*12.92,12.92,1.0/2.4);vec2 k=vec2(1.055,-0.055);
   return clamp(j.xx ,c*j.yy ,pow(c,j.zz )*k.xx +k.yy );}
  vec3 AToSrgbF3(vec3 c){vec3 j=vec3(0.0031308*12.92,12.92,1.0/2.4);vec2 k=vec2(1.055,-0.055);
   return clamp(j.xxx,c*j.yyy,pow(c,j.zzz)*k.xxx+k.yyy);}
  float AToTwoF1(float c){return sqrt(c);}
  vec2 AToTwoF2(vec2 c){return sqrt(c);}
  vec3 AToTwoF3(vec3 c){return sqrt(c);}
  float AToThreeF1(float c){return pow(c,AF1_x(float(1.0/3.0)));}
  vec2 AToThreeF2(vec2 c){return pow(c,AF2_x(float(1.0/3.0)));}
  vec3 AToThreeF3(vec3 c){return pow(c,AF3_x(float(1.0/3.0)));}
  float AFrom709F1(float c){vec3 j=vec3(0.081/4.5,1.0/4.5,1.0/0.45);vec2 k=vec2(1.0/1.099,0.099/1.099);
   return AZolSelF1(AZolSignedF1(c-j.x ),c*j.y ,pow(c*k.x +k.y ,j.z ));}
  vec2 AFrom709F2(vec2 c){vec3 j=vec3(0.081/4.5,1.0/4.5,1.0/0.45);vec2 k=vec2(1.0/1.099,0.099/1.099);
   return AZolSelF2(AZolSignedF2(c-j.xx ),c*j.yy ,pow(c*k.xx +k.yy ,j.zz ));}
  vec3 AFrom709F3(vec3 c){vec3 j=vec3(0.081/4.5,1.0/4.5,1.0/0.45);vec2 k=vec2(1.0/1.099,0.099/1.099);
   return AZolSelF3(AZolSignedF3(c-j.xxx),c*j.yyy,pow(c*k.xxx+k.yyy,j.zzz));}
  float AFromGammaF1(float c,float x){return pow(c,AF1_x(float(x)));}
  vec2 AFromGammaF2(vec2 c,float x){return pow(c,AF2_x(float(x)));}
  vec3 AFromGammaF3(vec3 c,float x){return pow(c,AF3_x(float(x)));}
  float AFromPqF1(float x){float p=pow(x,AF1_x(float(0.0126833)));
   return pow(ASatF1(p-AF1_x(float(0.835938)))/(AF1_x(float(18.8516))-AF1_x(float(18.6875))*p),AF1_x(float(6.27739)));}
  vec2 AFromPqF1(vec2 x){vec2 p=pow(x,AF2_x(float(0.0126833)));
   return pow(ASatF2(p-AF2_x(float(0.835938)))/(AF2_x(float(18.8516))-AF2_x(float(18.6875))*p),AF2_x(float(6.27739)));}
  vec3 AFromPqF1(vec3 x){vec3 p=pow(x,AF3_x(float(0.0126833)));
   return pow(ASatF3(p-AF3_x(float(0.835938)))/(AF3_x(float(18.8516))-AF3_x(float(18.6875))*p),AF3_x(float(6.27739)));}
  float AFromSrgbF1(float c){vec3 j=vec3(0.04045/12.92,1.0/12.92,2.4);vec2 k=vec2(1.0/1.055,0.055/1.055);
   return AZolSelF1(AZolSignedF1(c-j.x ),c*j.y ,pow(c*k.x +k.y ,j.z ));}
  vec2 AFromSrgbF2(vec2 c){vec3 j=vec3(0.04045/12.92,1.0/12.92,2.4);vec2 k=vec2(1.0/1.055,0.055/1.055);
   return AZolSelF2(AZolSignedF2(c-j.xx ),c*j.yy ,pow(c*k.xx +k.yy ,j.zz ));}
  vec3 AFromSrgbF3(vec3 c){vec3 j=vec3(0.04045/12.92,1.0/12.92,2.4);vec2 k=vec2(1.0/1.055,0.055/1.055);
   return AZolSelF3(AZolSignedF3(c-j.xxx),c*j.yyy,pow(c*k.xxx+k.yyy,j.zzz));}
  float AFromTwoF1(float c){return c*c;}
  vec2 AFromTwoF2(vec2 c){return c*c;}
  vec3 AFromTwoF3(vec3 c){return c*c;}
  float AFromThreeF1(float c){return c*c*c;}
  vec2 AFromThreeF2(vec2 c){return c*c*c;}
  vec3 AFromThreeF3(vec3 c){return c*c*c;}
 uvec2 ARmp8x8(uint a){return uvec2(ABfe(a,1u,3u),ABfiM(ABfe(a,3u,3u),a,1u));}
 uvec2 ARmpRed8x8(uint a){return uvec2(ABfiM(ABfe(a,2u,3u),a,1u),ABfiM(ABfe(a,3u,3u),ABfe(a,1u,2u),2u));}
 vec2 opAAbsF2(out vec2 d,in vec2 a){d=abs(a);return d;}
 vec3 opAAbsF3(out vec3 d,in vec3 a){d=abs(a);return d;}
 vec4 opAAbsF4(out vec4 d,in vec4 a){d=abs(a);return d;}
 vec2 opAAddF2(out vec2 d,in vec2 a,in vec2 b){d=a+b;return d;}
 vec3 opAAddF3(out vec3 d,in vec3 a,in vec3 b){d=a+b;return d;}
 vec4 opAAddF4(out vec4 d,in vec4 a,in vec4 b){d=a+b;return d;}
 vec2 opAAddOneF2(out vec2 d,in vec2 a,float b){d=a+AF2_x(float(b));return d;}
 vec3 opAAddOneF3(out vec3 d,in vec3 a,float b){d=a+AF3_x(float(b));return d;}
 vec4 opAAddOneF4(out vec4 d,in vec4 a,float b){d=a+AF4_x(float(b));return d;}
 vec2 opACpyF2(out vec2 d,in vec2 a){d=a;return d;}
 vec3 opACpyF3(out vec3 d,in vec3 a){d=a;return d;}
 vec4 opACpyF4(out vec4 d,in vec4 a){d=a;return d;}
 vec2 opALerpF2(out vec2 d,in vec2 a,in vec2 b,in vec2 c){d=ALerpF2(a,b,c);return d;}
 vec3 opALerpF3(out vec3 d,in vec3 a,in vec3 b,in vec3 c){d=ALerpF3(a,b,c);return d;}
 vec4 opALerpF4(out vec4 d,in vec4 a,in vec4 b,in vec4 c){d=ALerpF4(a,b,c);return d;}
 vec2 opALerpOneF2(out vec2 d,in vec2 a,in vec2 b,float c){d=ALerpF2(a,b,AF2_x(float(c)));return d;}
 vec3 opALerpOneF3(out vec3 d,in vec3 a,in vec3 b,float c){d=ALerpF3(a,b,AF3_x(float(c)));return d;}
 vec4 opALerpOneF4(out vec4 d,in vec4 a,in vec4 b,float c){d=ALerpF4(a,b,AF4_x(float(c)));return d;}
 vec2 opAMaxF2(out vec2 d,in vec2 a,in vec2 b){d=max(a,b);return d;}
 vec3 opAMaxF3(out vec3 d,in vec3 a,in vec3 b){d=max(a,b);return d;}
 vec4 opAMaxF4(out vec4 d,in vec4 a,in vec4 b){d=max(a,b);return d;}
 vec2 opAMinF2(out vec2 d,in vec2 a,in vec2 b){d=min(a,b);return d;}
 vec3 opAMinF3(out vec3 d,in vec3 a,in vec3 b){d=min(a,b);return d;}
 vec4 opAMinF4(out vec4 d,in vec4 a,in vec4 b){d=min(a,b);return d;}
 vec2 opAMulF2(out vec2 d,in vec2 a,in vec2 b){d=a*b;return d;}
 vec3 opAMulF3(out vec3 d,in vec3 a,in vec3 b){d=a*b;return d;}
 vec4 opAMulF4(out vec4 d,in vec4 a,in vec4 b){d=a*b;return d;}
 vec2 opAMulOneF2(out vec2 d,in vec2 a,float b){d=a*AF2_x(float(b));return d;}
 vec3 opAMulOneF3(out vec3 d,in vec3 a,float b){d=a*AF3_x(float(b));return d;}
 vec4 opAMulOneF4(out vec4 d,in vec4 a,float b){d=a*AF4_x(float(b));return d;}
 vec2 opANegF2(out vec2 d,in vec2 a){d=-a;return d;}
 vec3 opANegF3(out vec3 d,in vec3 a){d=-a;return d;}
 vec4 opANegF4(out vec4 d,in vec4 a){d=-a;return d;}
 vec2 opARcpF2(out vec2 d,in vec2 a){d=ARcpF2(a);return d;}
 vec3 opARcpF3(out vec3 d,in vec3 a){d=ARcpF3(a);return d;}
 vec4 opARcpF4(out vec4 d,in vec4 a){d=ARcpF4(a);return d;}
vec4 FsrRcasLoadF(ivec2 p){return texelFetch(origen,clamp(p,ivec2(0),ivec2(rampa.desplazamiento.zw)-1),0);}
void FsrRcasInputF(inout float r,inout float g,inout float b){}
 void FsrEasuCon(
out uvec4 con0,
out uvec4 con1,
out uvec4 con2,
out uvec4 con3,
float inputViewportInPixelsX,
float inputViewportInPixelsY,
float inputSizeInPixelsX,
float inputSizeInPixelsY,
float outputSizeInPixelsX,
float outputSizeInPixelsY){
 con0[0]=floatBitsToUint(float(inputViewportInPixelsX*ARcpF1(outputSizeInPixelsX)));
 con0[1]=floatBitsToUint(float(inputViewportInPixelsY*ARcpF1(outputSizeInPixelsY)));
 con0[2]=floatBitsToUint(float(AF1_x(float(0.5))*inputViewportInPixelsX*ARcpF1(outputSizeInPixelsX)-AF1_x(float(0.5))));
 con0[3]=floatBitsToUint(float(AF1_x(float(0.5))*inputViewportInPixelsY*ARcpF1(outputSizeInPixelsY)-AF1_x(float(0.5))));
 con1[0]=floatBitsToUint(float(ARcpF1(inputSizeInPixelsX)));
 con1[1]=floatBitsToUint(float(ARcpF1(inputSizeInPixelsY)));
 con1[2]=floatBitsToUint(float(AF1_x(float(1.0))*ARcpF1(inputSizeInPixelsX)));
 con1[3]=floatBitsToUint(float(AF1_x(float(-1.0))*ARcpF1(inputSizeInPixelsY)));
 con2[0]=floatBitsToUint(float(AF1_x(float(-1.0))*ARcpF1(inputSizeInPixelsX)));
 con2[1]=floatBitsToUint(float(AF1_x(float(2.0))*ARcpF1(inputSizeInPixelsY)));
 con2[2]=floatBitsToUint(float(AF1_x(float(1.0))*ARcpF1(inputSizeInPixelsX)));
 con2[3]=floatBitsToUint(float(AF1_x(float(2.0))*ARcpF1(inputSizeInPixelsY)));
 con3[0]=floatBitsToUint(float(AF1_x(float(0.0))*ARcpF1(inputSizeInPixelsX)));
 con3[1]=floatBitsToUint(float(AF1_x(float(4.0))*ARcpF1(inputSizeInPixelsY)));
 con3[2]=con3[3]=0;}
 void FsrEasuConOffset(
    out uvec4 con0,
    out uvec4 con1,
    out uvec4 con2,
    out uvec4 con3,
    float inputViewportInPixelsX,
    float inputViewportInPixelsY,
    float inputSizeInPixelsX,
    float inputSizeInPixelsY,
    float outputSizeInPixelsX,
    float outputSizeInPixelsY,
    float inputOffsetInPixelsX,
    float inputOffsetInPixelsY) {
    FsrEasuCon(con0, con1, con2, con3, inputViewportInPixelsX, inputViewportInPixelsY, inputSizeInPixelsX, inputSizeInPixelsY, outputSizeInPixelsX, outputSizeInPixelsY);
    con0[2] = floatBitsToUint(float(AF1_x(float(0.5)) * inputViewportInPixelsX * ARcpF1(outputSizeInPixelsX) - AF1_x(float(0.5)) + inputOffsetInPixelsX));
    con0[3] = floatBitsToUint(float(AF1_x(float(0.5)) * inputViewportInPixelsY * ARcpF1(outputSizeInPixelsY) - AF1_x(float(0.5)) + inputOffsetInPixelsY));
}
 void FsrRcasCon(
out uvec4 con,
float sharpness){
 sharpness=exp2(float(-sharpness));
 vec2 hSharp=vec2(sharpness,sharpness);
 con[0]=floatBitsToUint(float(sharpness));
 con[1]=packHalf2x16(hSharp);
 con[2]=0;
 con[3]=0;}
 vec4 FsrRcasLoadF(ivec2 p);
 void FsrRcasInputF(inout float r,inout float g,inout float b);
 void FsrRcasF(
 out float pixR,
 out float pixG,
 out float pixB,
 uvec2 ip,
 uvec4 con){
  ivec2 sp=ivec2(ip);
  vec3 b=FsrRcasLoadF(sp+ivec2( 0,-1)).rgb;
  vec3 d=FsrRcasLoadF(sp+ivec2(-1, 0)).rgb;
   vec3 e=FsrRcasLoadF(sp).rgb;
  vec3 f=FsrRcasLoadF(sp+ivec2( 1, 0)).rgb;
  vec3 h=FsrRcasLoadF(sp+ivec2( 0, 1)).rgb;
  float bR=b.r;
  float bG=b.g;
  float bB=b.b;
  float dR=d.r;
  float dG=d.g;
  float dB=d.b;
  float eR=e.r;
  float eG=e.g;
  float eB=e.b;
  float fR=f.r;
  float fG=f.g;
  float fB=f.b;
  float hR=h.r;
  float hG=h.g;
  float hB=h.b;
  FsrRcasInputF(bR,bG,bB);
  FsrRcasInputF(dR,dG,dB);
  FsrRcasInputF(eR,eG,eB);
  FsrRcasInputF(fR,fG,fB);
  FsrRcasInputF(hR,hG,hB);
  float bL=bB*AF1_x(float(0.5))+(bR*AF1_x(float(0.5))+bG);
  float dL=dB*AF1_x(float(0.5))+(dR*AF1_x(float(0.5))+dG);
  float eL=eB*AF1_x(float(0.5))+(eR*AF1_x(float(0.5))+eG);
  float fL=fB*AF1_x(float(0.5))+(fR*AF1_x(float(0.5))+fG);
  float hL=hB*AF1_x(float(0.5))+(hR*AF1_x(float(0.5))+hG);
  float nz=AF1_x(float(0.25))*bL+AF1_x(float(0.25))*dL+AF1_x(float(0.25))*fL+AF1_x(float(0.25))*hL-eL;
  nz=ASatF1(abs(nz)*APrxMedRcpF1(AMax3F1(AMax3F1(bL,dL,eL),fL,hL)-AMin3F1(AMin3F1(bL,dL,eL),fL,hL)));
  nz=AF1_x(float(-0.5))*nz+AF1_x(float(1.0));
  float mn4R=min(AMin3F1(bR,dR,fR),hR);
  float mn4G=min(AMin3F1(bG,dG,fG),hG);
  float mn4B=min(AMin3F1(bB,dB,fB),hB);
  float mx4R=max(AMax3F1(bR,dR,fR),hR);
  float mx4G=max(AMax3F1(bG,dG,fG),hG);
  float mx4B=max(AMax3F1(bB,dB,fB),hB);
  vec2 peakC=vec2(1.0,-1.0*4.0);
  float hitMinR=min(mn4R,eR)*ARcpF1(AF1_x(float(4.0))*mx4R);
  float hitMinG=min(mn4G,eG)*ARcpF1(AF1_x(float(4.0))*mx4G);
  float hitMinB=min(mn4B,eB)*ARcpF1(AF1_x(float(4.0))*mx4B);
  float hitMaxR=(peakC.x-max(mx4R,eR))*ARcpF1(AF1_x(float(4.0))*mn4R+peakC.y);
  float hitMaxG=(peakC.x-max(mx4G,eG))*ARcpF1(AF1_x(float(4.0))*mn4G+peakC.y);
  float hitMaxB=(peakC.x-max(mx4B,eB))*ARcpF1(AF1_x(float(4.0))*mn4B+peakC.y);
  float lobeR=max(-hitMinR,hitMaxR);
  float lobeG=max(-hitMinG,hitMaxG);
  float lobeB=max(-hitMinB,hitMaxB);
  float lobe=max(AF1_x(float(-(0.25-(1.0/16.0)))),min(AMax3F1(lobeR,lobeG,lobeB),AF1_x(float(0.0))))*uintBitsToFloat(uint(con.x));
  float rcpL=APrxMedRcpF1(AF1_x(float(4.0))*lobe+AF1_x(float(1.0)));
  pixR=(lobe*bR+lobe*dR+lobe*hR+lobe*fR+eR)*rcpL;
  pixG=(lobe*bG+lobe*dG+lobe*hG+lobe*fG+eG)*rcpL;
  pixB=(lobe*bB+lobe*dB+lobe*hB+lobe*fB+eB)*rcpL;
  return;}
 void FsrLfgaF(inout vec3 c,vec3 t,float a){c+=(t*AF3_x(float(a)))*min(AF3_x(float(1.0))-c,c);}
 void FsrSrtmF(inout vec3 c){c*=AF3_x(float(ARcpF1(AMax3F1(c.r,c.g,c.b)+AF1_x(float(1.0)))));}
 void FsrSrtmInvF(inout vec3 c){c*=AF3_x(float(ARcpF1(max(AF1_x(float(1.0/32768.0)),AF1_x(float(1.0))-AMax3F1(c.r,c.g,c.b)))));}
 float FsrTepdDitF(uvec2 p,uint f){
  float x=AF1_x(float(p.x+f));
  float y=AF1_x(float(p.y));
  float a=AF1_x(float((1.0+sqrt(5.0))/2.0));
  float b=AF1_x(float(1.0/3.69));
  x=x*a+(y*b);
  return AFractF1(x);}
 void FsrTepdC8F(inout vec3 c,float dit){
  vec3 n=sqrt(c);
  n=floor(n*AF3_x(float(255.0)))*AF3_x(float(1.0/255.0));
  vec3 a=n*n;
  vec3 b=n+AF3_x(float(1.0/255.0));b=b*b;
  vec3 r=(c-b)*APrxMedRcpF3(a-b);
  c=ASatF3(n+AGtZeroF3(AF3_x(float(dit))-r)*AF3_x(float(1.0/255.0)));}
 void FsrTepdC10F(inout vec3 c,float dit){
  vec3 n=sqrt(c);
  n=floor(n*AF3_x(float(1023.0)))*AF3_x(float(1.0/1023.0));
  vec3 a=n*n;
  vec3 b=n+AF3_x(float(1.0/1023.0));b=b*b;
  vec3 r=(c-b)*APrxMedRcpF3(a-b);
  c=ASatF3(n+AGtZeroF3(AF3_x(float(dit))-r)*AF3_x(float(1.0/1023.0)));}
)FSR";
