from pathlib import Path
p=Path(__file__).parent
src=(p.parent/'frame500/compare.cpp').read_text(encoding='utf-8-sig')
src=src.replace('const int forkFrame=std::stoi(argv[3]), horizon=std::stoi(argv[4]);','const int forkFrame=std::stoi(argv[3]), horizon=std::stoi(argv[4]);\n const int detailedFrames=3;')
src=src.replace('for(int frame=forkFrame+1;frame<=forkFrame+horizon;frame++){','const int branchHorizon=branch=="original_check"?std::min(horizon,3):horizon;\n  for(int frame=forkFrame+1;frame<=forkFrame+branchHorizon;frame++){\n   const bool detailed=frame<=forkFrame+detailedFrames;')
src=src.replace('forceStep();saveState(branch+', 'forceStep();if(detailed)saveState(branch+')
src=src.replace('   saveState(branch+"/frame_"+std::to_string(frame)+"_initialized");','   if(detailed)saveState(branch+"/frame_"+std::to_string(frame)+"_initialized");')
src=src.replace('saveState(step+"_before");','if(detailed)saveState(step+"_before");').replace('saveState(step+"_after");','if(detailed)saveState(step+"_after");')
src=src.replace(' if(argc<5)return 2;', ' if(argc<5)return 2;')
src=src.replace('forceStep();ts->step(model);', 'forceStep();ts->step(model);\n  {out=rootOut+"/baseline_positions";fs::create_directories(out);std::vector<Real> pos;for(unsigned i=0;i<pd.size();i++)for(int k=0;k<3;k++)pos.push_back(pd.getPosition(i)[k]);save("frame_"+std::to_string(frame),pos,3);out=rootOut;}')
(p/'compare.cpp').write_text(src,encoding='utf8')
