#include <chrono>
#include <cstdio>
#include <cstring>
void MultMatrix(float m0[4][4],float m1[4][4],float dest[4][4]);
int main(){
 float a[4][4]={{1,2,3,4},{5,6,7,8},{9,10,11,12},{13,14,15,16}};
 float b[4][4]={{.2f,-.5f,.125f,2},{1,.3f,.9f,5},{6,-.4f,.1f,7},{1,2,3,4}};
 float c[4][4]; volatile float checksum=0;
 MultMatrix(a,b,c);
 for(int r=0;r<7;++r){
 auto start=std::chrono::steady_clock::now();
 for(unsigned i=0;i<2000000;++i){a[0][0]=float(i%101)*.125f;MultMatrix(a,b,c);checksum+=c[i%4][(i/4)%4];}
 auto end=std::chrono::steady_clock::now();
 std::printf("%.4f\n",std::chrono::duration<double,std::nano>(end-start).count()/2000000);
 }
 return checksum==0;
}
