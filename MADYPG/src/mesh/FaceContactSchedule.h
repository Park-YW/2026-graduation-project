#pragma once
// Internal mode 17 is the user-visible variation 16-1.
inline bool isFaceContactSequence(int mode) { return mode == 16 || mode == 17; }
inline bool shouldRunFaceContact(int mode, unsigned iteration) {
  return mode == 16 || (mode == 17 && iteration > 0 && iteration % 5 == 0);
}
