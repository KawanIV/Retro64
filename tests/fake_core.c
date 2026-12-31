/* Synthetic Libretro fixture. NOT a game or N64 emulator. */
#include <stdbool.h>
#include <stdint.h>
#include <stddef.h>
#include <string.h>
struct game;
struct info;
struct geometry { unsigned bw,bh,mw,mh; float ar; };
struct timing { double fps, sample_rate; };
struct av { struct geometry g; struct timing t; };
static void (*video)(const void *,unsigned,unsigned,size_t);
static void (*audio)(int16_t,int16_t);
static size_t (*batch)(const int16_t *,size_t);
static void (*poll)(void);
static int16_t (*input)(unsigned,unsigned,unsigned,unsigned);
static unsigned counter;
static uint8_t memory[4];
void retro_set_environment(bool (*cb)(unsigned,void *)) { (void)cb; }
void retro_set_video_refresh(void (*cb)(const void *,unsigned,unsigned,size_t)){video=cb;}
void retro_set_audio_sample(void (*cb)(int16_t,int16_t)){audio=cb;}
void retro_set_audio_sample_batch(size_t (*cb)(const int16_t *,size_t)){batch=cb;}
void retro_set_input_poll(void (*cb)(void)){poll=cb;}
void retro_set_input_state(int16_t (*cb)(unsigned,unsigned,unsigned,unsigned)){input=cb;}
unsigned retro_api_version(void){return 1;}
void retro_init(void){counter=0;}
void retro_deinit(void){}
void retro_get_system_info(struct info *i){(void)i;}
void retro_get_system_av_info(struct av *a){a->g=(struct geometry){1,1,1,1,1.f}; a->t=(struct timing){60.,48000.};}
void retro_set_controller_port_device(unsigned p,unsigned d){(void)p;(void)d;}
void retro_reset(void){counter=0;}
bool retro_load_game(const struct game *g){(void)g;return true;}
bool retro_load_game_special(unsigned t,const struct game *g,size_t n){(void)t;(void)g;(void)n;return true;}
void retro_unload_game(void){}
size_t retro_serialize_size(void){return sizeof counter;}
bool retro_serialize(void *d,size_t n){if(n!=sizeof counter)return false;memcpy(d,&counter,n);return true;}
bool retro_unserialize(const void *d,size_t n){if(n!=sizeof counter)return false;memcpy(&counter,d,n);return true;}
void retro_cheat_reset(void){}
void retro_cheat_set(unsigned i,bool e,const char *c){(void)i;(void)e;(void)c;}
unsigned retro_get_region(void){return 0;}
void *retro_get_memory_data(unsigned i){(void)i;return memory;}
size_t retro_get_memory_size(unsigned i){(void)i;return sizeof memory;}
void retro_run(void){
  static uint32_t frame=0xff102030;
  static int16_t pcm[8]={0};
  if(poll)poll();
  if(input)(void)input(0,1,0,0);
  if(video)video(counter%2?NULL:&frame,1,1,4);
  if(audio)audio(0,0);
  if(batch)(void)batch(pcm,4);
  ++counter;
}
