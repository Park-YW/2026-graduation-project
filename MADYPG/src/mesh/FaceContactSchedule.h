#pragma once
#include <string>
// Triangle contact variants. Internal ids continue after the SDF sequences 0..15.
//
//  id  name     when limitMotion runs in one step (25 iterations)        kernel       clip
//  16  16       after the prediction and after every iteration (26)      sequential   stop
//  17  16-1     after iterations 5,10,15,20,25 (5)                       sequential   stop
//  18  16-2     as 16 (26)                                               parallel     stop
//  19  16-1-1   after iterations 3,6,...,24 (8)                          sequential   stop
//  20  16-1-2   after iterations 2,4,...,24 (12)                         sequential   stop
//  21  16-1-3   after iterations 3,6,...,24 and 25 (9)                   sequential   stop
//  22  16-1-4   after iterations 2,4,...,24 and 25 (13)                  sequential   stop
//  23  16-1-5   after iteration 25 only (1)                              sequential   stop
//  24  16-1-6   as 16-1 (5)                                              sequential   slide
//  25  16-1-7   as 16-1 (5)                                              parallel     stop
//  26  16-1-8   as 16-1-3 (9)                                            parallel     stop
//  27  16-3     as 16 (26)                                               sequential   slide
//  28  16-1-9   as 16-1 (5), keep push but disable movement clipping      sequential   none
//  29  17       as 16-1 (5)                                              parallel     slide
//  30  17-1     as 17, cap each gathered vertex push at 10 mm
//
// GUI mode 18 connects a real FaceContactGpu backend. CPU-only lab is the reference.
// kernel "parallel": SweptFaceContact::parallelKernels (face kernel + vertex kernel).
// clip "slide":      SweptFaceContact::slideClip (only the normal part of a move is cut).
struct FaceContactMode {
  const char* name;
  int period;            // 0: no periodic call
  bool afterPrediction;  // iteration 0
  bool afterLast;        // iteration == total
  bool parallelKernels;
  bool slideClip;
  bool disableMotionLimit = false;
  float maxPushMeters = 0.f; // zero keeps the unrestricted push
};
constexpr int kFirstFaceContactSequence = 16;
constexpr int kLastPhysicsSequence = 30;
inline const FaceContactMode* faceContactMode(int mode) {
  static const FaceContactMode table[] = {
    {"16",     1, true,  false, false, false},
    {"16-1",   5, false, false, false, false},
    {"16-2",   1, true,  false, true,  false},
    {"16-1-1", 3, false, false, false, false},
    {"16-1-2", 2, false, false, false, false},
    {"16-1-3", 3, false, true,  false, false},
    {"16-1-4", 2, false, true,  false, false},
    {"16-1-5", 0, false, true,  false, false},
    {"16-1-6", 5, false, false, false, true},
    {"16-1-7", 5, false, false, true,  false},
    {"16-1-8", 3, false, true,  true,  false},
    {"16-3",   1, true,  false, false, true},
    {"16-1-9", 5, false, false, false, false, true},
    {"17",     5, false, false, true,  true},
    {"17-1",   5, false, false, true,  true, false, 0.010f},
  };
  return mode >= kFirstFaceContactSequence && mode <= kLastPhysicsSequence ? &table[mode - kFirstFaceContactSequence] : nullptr;
}
inline bool isFaceContactSequence(int mode) { return faceContactMode(mode) != nullptr; }
// total: number of position iterations of the step. Callers that pass no total
// (16 and 16-1 experiments) get the previous behaviour.
inline bool shouldRunFaceContact(int mode, unsigned iteration, unsigned total = 0) {
  const FaceContactMode* m = faceContactMode(mode);
  if (!m) return false;
  if (iteration == 0) return m->afterPrediction;
  if (m->afterLast && iteration == total) return true;
  return m->period > 0 && iteration % unsigned(m->period) == 0;
}
// Display name "17" resolves to id 29. Internal id 17 remains 16-1.
// "16-1", "16-2", "16-3", "16-1-3", ... or a plain number.
inline int physicsSequenceFromName(const std::string& value) {
  for (int mode = kFirstFaceContactSequence; mode <= kLastPhysicsSequence; ++mode)
    if (value == faceContactMode(mode)->name) return mode;
  return std::stoi(value);
}
