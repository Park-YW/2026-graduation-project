#include "mesh/FaceContactSchedule.h"
#include <vector>
#include <iostream>
#include <stdexcept>
int main(){
 const std::vector<std::vector<unsigned>> expected={
 {0,1,2,3,4,5,6,7,8,9,10,11,12,13,14,15,16,17,18,19,20,21,22,23,24,25},
 {5,10,15,20,25},
 {0,1,2,3,4,5,6,7,8,9,10,11,12,13,14,15,16,17,18,19,20,21,22,23,24,25},
 {3,6,9,12,15,18,21,24},{2,4,6,8,10,12,14,16,18,20,22,24},
 {3,6,9,12,15,18,21,24,25},{2,4,6,8,10,12,14,16,18,20,22,24,25},
 {25},{5,10,15,20,25},{5,10,15,20,25},{3,6,9,12,15,18,21,24,25},
 {0,1,2,3,4,5,6,7,8,9,10,11,12,13,14,15,16,17,18,19,20,21,22,23,24,25},
 {5,10,15,20,25}, // 16-1-9
 {5,10,15,20,25}, // 17
 {5,10,15,20,25}  // 17-1
 };
 if(expected.size()!=kLastPhysicsSequence-kFirstFaceContactSequence+1)
   throw std::runtime_error("missing or extra mode schedule");
 for(int m=kFirstFaceContactSequence;m<=kLastPhysicsSequence;++m){std::vector<unsigned> actual;for(unsigned i=0;i<=25;++i)if(shouldRunFaceContact(m,i,25))actual.push_back(i);
 if(actual!=expected[m-kFirstFaceContactSequence]||physicsSequenceFromName(faceContactMode(m)->name)!=m)throw std::runtime_error("schedule mismatch");
 std::cout<<faceContactMode(m)->name<<":";for(auto i:actual)std::cout<<" "<<i;std::cout<<"\n";}
 if(shouldRunFaceContact(15,25,25)||!shouldRunFaceContact(21,7,7)||shouldRunFaceContact(21,0,7))return 2;
 for(int m=kFirstFaceContactSequence;m<=kLastPhysicsSequence;++m)if(faceContactMode(m)->disableMotionLimit!=(m==28))return 3;
 for(int m : {29,30}) {
   const auto& mode=*faceContactMode(m);
   const char* name=m==29 ? "17" : "17-1";
   if(physicsSequenceFromName(name)!=m || !mode.parallelKernels || !mode.slideClip ||
      mode.maxPushMeters!=(m==29 ? 0.f : 0.010f))
     throw std::runtime_error("17 or 17-1 mode configuration mismatch");
 }
 std::cout<<"PASS all names, exact 25-iteration schedules, non-25 final iteration\n";
}
