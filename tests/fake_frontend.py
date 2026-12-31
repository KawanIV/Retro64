#!/usr/bin/env python3
"""Synthetic frontend used exclusively by the tests; never use for real benchmarks."""
import ctypes as c
import os
import sys
import time

if "--help" in sys.argv:
    print("Synthetic fixture --max-frames")
    sys.exit(0)
if "--version" in sys.argv:
    print("Synthetic fixture ONLY")
    sys.exit(0)

class Geometry(c.Structure):
    _fields_ = [(k,c.c_uint) for k in ("bw","bh","mw","mh")] + [("ar",c.c_float)]
class Timing(c.Structure):
    _fields_ = [("fps",c.c_double),("sample_rate",c.c_double)]
class AV(c.Structure):
    _fields_ = [("g",Geometry),("t",Timing)]

proxy = c.CDLL(sys.argv[sys.argv.index("-L")+1])
assert proxy.retro_api_version() == 1
video_events = []
audio_events = []
VIDEO = c.CFUNCTYPE(None,c.c_void_p,c.c_uint,c.c_uint,c.c_size_t)
AUDIO = c.CFUNCTYPE(None,c.c_int16,c.c_int16)
BATCH = c.CFUNCTYPE(c.c_size_t,c.c_void_p,c.c_size_t)
POLL = c.CFUNCTYPE(None)
INPUT = c.CFUNCTYPE(c.c_int16,c.c_uint,c.c_uint,c.c_uint,c.c_uint)
video = VIDEO(lambda data,w,h,p: video_events.append(bool(data)))
audio = AUDIO(lambda l,r: audio_events.append((l,r)))
batch = BATCH(lambda data,n: n-1)
poll = POLL(lambda: None)
input_state = INPUT(lambda *args: 0)
shutdown = False
def environment(cmd, data):
    global shutdown
    if cmd == 7:
        shutdown = True
        return True
    return False
env = c.CFUNCTYPE(c.c_bool,c.c_uint,c.c_void_p)(environment)
proxy.retro_set_environment(env)
proxy.retro_set_video_refresh(video)
proxy.retro_set_audio_sample(audio)
proxy.retro_set_audio_sample_batch(batch)
proxy.retro_set_input_poll(poll)
proxy.retro_set_input_state(input_state)
proxy.retro_init()
av = AV()
proxy.retro_get_system_av_info(c.byref(av))
assert av.t.fps == 60
proxy.retro_load_game.restype = c.c_bool
assert proxy.retro_load_game(None)
frames = int(sys.argv[sys.argv.index("--max-frames")+1])
for i in range(frames):
    proxy.retro_run()
    time.sleep(.001)
    if shutdown and os.environ.get("RETRO64_TEST_FRONTEND_MODE") != "overrun":
        frames = i + 1
        break
assert len(video_events) == frames and len(audio_events) == frames
proxy.retro_serialize_size.restype = c.c_size_t
buf = c.create_string_buffer(proxy.retro_serialize_size())
proxy.retro_serialize.restype = c.c_bool
assert proxy.retro_serialize(buf,len(buf))
assert int.from_bytes(buf.raw,sys.byteorder) == frames
proxy.retro_reset()
proxy.retro_unserialize.restype = c.c_bool
assert proxy.retro_unserialize(buf,len(buf))
proxy.retro_unload_game()
proxy.retro_deinit()

# Simulate RetroArch unloading content but never leaving the menu.
if os.environ.get("RETRO64_TEST_FRONTEND_MODE") == "menu":
    while True:
        time.sleep(1)
