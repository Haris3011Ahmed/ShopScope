// Expense and inventory summaries using fixed arrays and structs.
#include <iostream>
#include <iomanip>
#include <string>
const int MAX_ROWS=20000;
struct Row { char label[201]; double amount; };
struct Group { char label[201]; double amount; };
// Static storage: about 8.6 MB of rows and groups would overflow the default stack.
static Row rows[MAX_ROWS];
static Group groups[MAX_ROWS];
int main(int argc,char**argv){if(argc!=2)return 2;int n=0,g=0;double total=0,high=0;
// Full double precision: the default of 6 significant digits rounds money totals.
std::cout<<std::setprecision(17);
std::string line;while(std::getline(std::cin,line)){if(n>=MAX_ROWS)return 3;std::size_t tab=line.find('\t');if(tab==std::string::npos)continue;std::string label=line.substr(0,tab);double amount=0;try{amount=std::stod(line.substr(tab+1));}catch(...){continue;}int len=(int)label.size();if(len>200){len=200;label.resize(200);}for(int i=0;i<len;i++)rows[n].label[i]=label[i];rows[n].label[len]='\0';rows[n++].amount=amount;total+=amount;if(amount>high)high=amount;int k=0;for(;k<g;k++)if(std::string(groups[k].label)==label)break;if(k==g){for(int i=0;i<len;i++)groups[g].label[i]=label[i];groups[g].label[len]='\0';groups[g].amount=0;g++;}groups[k].amount+=amount;}
for(int i=0;i<g;i++)for(int j=i+1;j<g;j++)if(groups[j].amount>groups[i].amount){Group t=groups[i];groups[i]=groups[j];groups[j]=t;}
std::cout<<total<<'\t'<<(n?total/n:0)<<'\t'<<high<<'\t'<<n<<'\n';for(int i=0;i<g;i++)std::cout<<groups[i].label<<'\t'<<groups[i].amount<<'\n';}
