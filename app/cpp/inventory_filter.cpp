// Filter catalog records using fixed arrays and structs.
#include <iostream>
#include <string>
#include <cstdlib>
#include <cctype>
const int MAX=20000;
struct Product{int id,category,stock,threshold,active;char name[201];};
int main(int argc,char**argv){int category=argc>1?std::atoi(argv[1]):-1;std::string search=argc>2?argv[2]:"";bool low=argc>3&&std::string(argv[3])=="1";bool inactive=argc>4&&std::string(argv[4])=="1";Product p[MAX];int n=0;std::string line;while(std::getline(std::cin,line)){if(n>=MAX)return 2;std::size_t a=line.find('\t'),b=line.find('\t',a+1),c=line.find('\t',b+1),d=line.find('\t',c+1),e=line.find('\t',d+1),f=line.find('\t',e+1);if(f==std::string::npos)continue;try{p[n].id=std::stoi(line.substr(0,a));p[n].category=std::stoi(line.substr(a+1,b-a-1));p[n].stock=std::stoi(line.substr(b+1,c-b-1));p[n].threshold=std::stoi(line.substr(c+1,d-c-1));p[n].active=std::stoi(line.substr(d+1,e-d-1));}catch(...){continue;}std::string name=line.substr(e+1);int len=(int)name.size();if(len>200)len=200;for(int i=0;i<len;i++)p[n].name[i]=name[i];p[n].name[len]=0;n++;}
for(int i=0;i<n;i++){std::string name=p[i].name;bool matches=search.empty();for(std::size_t j=0;!matches&&j+search.size()<=name.size();j++){std::size_t k=0;for(;k<search.size();k++)if(std::tolower((unsigned char)name[j+k])!=std::tolower((unsigned char)search[k]))break;if(k==search.size())matches=true;}if(category>=0&&p[i].category!=category)continue;if(!inactive&&!p[i].active)continue;if(low&&p[i].stock>p[i].threshold)continue;if(matches)std::cout<<p[i].id<<'\n';}}
