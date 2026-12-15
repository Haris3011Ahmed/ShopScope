// Read CSV records without STL containers; output each field as tab-delimited text.
#include <iostream>
#include <string>
int main(){std::string line;while(std::getline(std::cin,line)){bool quoted=false;std::string field;for(std::size_t i=0;i<line.size();i++){char c=line[i];if(c=='"'){if(quoted&&i+1<line.size()&&line[i+1]=='"'){field+='"';i++;}else quoted=!quoted;}else if(c==','&&!quoted){std::cout<<field<<'\t';field.clear();}else field+=c;}std::cout<<field<<'\n';}}
