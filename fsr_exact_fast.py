"""Specialize AMD EASU's degenerate deringing clamp without approximating edges.

The final clamp is to the min/max of the four central RGB samples. If all four
are identical, that clamp forces the result to their common color regardless
of the outer taps. The production input is RGBA8 UNORM (finite values).
AMD's full EASU path remains unchanged for every nonconstant central footprint.
"""


def constant_footprint_fast_path(source: str) -> str:
    start = source.index(' void FsrEasuF(')
    stop = source.index('\n#endif', start)
    body = source[start:stop]
    outer = ('  AF4 bczzR=FsrEasuRF(p0);\n'
             '  AF4 bczzG=FsrEasuGF(p0);\n'
             '  AF4 bczzB=FsrEasuBF(p0);\n')
    anchor = '  AF4 zzonR=FsrEasuRF(p3);'
    assert body.count(outer) == 1 and body.count(anchor) == 1
    guard = '''  // Exact shortcut: min4 == max4 fixes AMD's final deringing result.
  // Read the central six gathers first; skip the six outer gathers only when
  // all four nearest RGB texels are bitwise-equal finite UNORM colors.
  if(all(equal(ijfeR.zy,AF2_(ijfeR.z))) && all(equal(klhgR.wx,AF2_(ijfeR.z))) &&
     all(equal(ijfeG.zy,AF2_(ijfeG.z))) && all(equal(klhgG.wx,AF2_(ijfeG.z))) &&
     all(equal(ijfeB.zy,AF2_(ijfeB.z))) && all(equal(klhgB.wx,AF2_(ijfeB.z)))){
    pix=AF3(ijfeR.z,ijfeG.z,ijfeB.z);return;
  }
'''
    modified = body.replace(outer, '').replace(anchor, guard + outer + anchor)
    assert modified.replace(guard + outer + anchor, anchor).replace(
        '  AF4 ijfeR=FsrEasuRF(p1);', outer + '  AF4 ijfeR=FsrEasuRF(p1);', 1) == body
    return source[:start] + modified + source[stop:]
