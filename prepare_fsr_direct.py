"""Apply the EASU-only direct-output boundary after metrics instrumentation."""
from prepare_material_formats import once


def destinos(text):
    text = once(text, '  #include "fsr_pass.inc"',
                '  bool output_complete=false;\n  #include "fsr_pass.inc"\n  if(!output_complete){')
    return once(text,
                '  MarcarGpu(kGpuOtros);\n  ufc3::gpu::overlay::Draw(nucleo_,cmd);',
                '  }\n  MarcarGpu(kGpuOtros);\n  ufc3::gpu::overlay::Draw(nucleo_,cmd);')
