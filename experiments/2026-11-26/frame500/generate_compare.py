from pathlib import Path
here=Path(__file__).resolve().parent
parent=here.parent
s=(parent/'native_replay.cpp').read_text(encoding='utf-8-sig')
s=s[:s.index(' const std::string mode=')]
s=s.replace('#include <chrono>','#include <chrono>\n#include <cassert>')
s += (here/'compare_body.inc').read_text(encoding='utf-8-sig')
(here/'compare.cpp').write_text(s,encoding='utf8')
print('Generated compare.cpp')

