"""Build a transparent harness from the imported native probe's model setup.
The production engine and SweptFaceContact headers are compiled unmodified.
"""
from pathlib import Path
here=Path(__file__).resolve().parent
root=here.parents[1]
source=(root/'MADYPG/src/collision_probe.cpp').read_text(encoding='utf-8-sig')
source=source[:source.index(' auto snapshot=')]
source=source.replace('std::string out;', 'std::string out, data;')
source=source.replace('if(argc<2)return 2;out=argv[1];fs::create_directories(out+"/native");', 'if(argc<5)return 2;data=argv[1];out=argv[2];fs::create_directories(out);')
source=source.replace('const std::string input=out+', 'const std::string input=data+')
for typ in ('unsigned','float'):
    source=source.replace('arr<'+typ+'>(out+', 'arr<'+typ+'>(data+')
a=source.index(' std::vector<double> doubles')
b=source.index(' auto sdf=',a)
source=source[:a]+' auto grid=std::make_shared<CubicSDFCollisionDetection::Grid>(data+"/native/foot.cdf");\n'+source[b:]
a=source.index(' if(argc==4&&')
b=source.index(' CubicSDFCollisionDetection cd;',a)
source=source[:a]+source[b:]
source='#include <chrono>\n#include "mesh/SweptFaceContact.h"\n'+source
source+=(here/'replay_body.inc').read_text(encoding='utf8')
(here/'native_replay.cpp').write_text(source,encoding='utf8')
print('Generated native_replay.cpp from imported model construction')
