// ShopScope pair analysis using only structs, fixed arrays, pointers and strings.
// Input: transaction id<TAB>product id<TAB>product name, one row per item.
#include <iostream>
#include <string>
#include <cstdlib>
#include <iomanip>

const int MAX_ITEMS = 50000;
const int MAX_PRODUCTS = 1000;
const int MAX_TRANSACTIONS = 10000;
struct Item { int transaction; int product; char name[201]; };
struct ProductCount { int id; int count; char name[201]; };
struct PairCount { int a; int b; int count; };

int main(int argc, char** argv) {
    std::cout << std::setprecision(10);
    double minSupport = argc > 1 ? std::atof(argv[1]) : 0.02;
    double minConfidence = argc > 2 ? std::atof(argv[2]) : 0.15;
    static Item items[MAX_ITEMS];
    static ProductCount products[MAX_PRODUCTS];
    static PairCount pairs[MAX_ITEMS];
    static int transactionIds[MAX_TRANSACTIONS];
    int itemCount=0, productCount=0, pairCount=0, transactionCount=0;
    std::string line;
    while (std::getline(std::cin,line)) {
        if (itemCount >= MAX_ITEMS) return 2;
        std::size_t first=line.find('\t'), second=line.find('\t', first==std::string::npos?first:first+1);
        if(first==std::string::npos||second==std::string::npos) continue;
        int tx=0,id=0;
        try { tx=std::stoi(line.substr(0,first)); id=std::stoi(line.substr(first+1,second-first-1)); }
        catch(...) { continue; }
        int pi=-1; for(int i=0;i<productCount;i++) if(products[i].id==id){pi=i;break;}
        if(pi<0){if(productCount>=MAX_PRODUCTS)return 3;pi=productCount++;products[pi].id=id;products[pi].count=0;
            std::string n=line.substr(second+1); if(n.size()>200)n.resize(200); for(int j=0;j<(int)n.size();j++)products[pi].name[j]=n[j];products[pi].name[n.size()]='\0';}
        bool seen=false; for(int i=0;i<itemCount;i++)if(items[i].transaction==tx&&items[i].product==id){seen=true;break;}
        if(seen)continue;
        items[itemCount].transaction=tx;items[itemCount].product=id;itemCount++;
        int ti=-1;for(int i=0;i<transactionCount;i++)if(transactionIds[i]==tx){ti=i;break;}
        if(ti<0){if(transactionCount>=MAX_TRANSACTIONS)return 4;transactionIds[transactionCount++]=tx;}
    }
    for(int i=0;i<itemCount;i++){for(int p=0;p<productCount;p++)if(products[p].id==items[i].product){products[p].count++;break;}}
    for(int i=0;i<itemCount;i++)for(int j=i+1;j<itemCount;j++)if(items[i].transaction==items[j].transaction){
        int a=items[i].product,b=items[j].product;if(a>b){int t=a;a=b;b=t;} int k=0;for(;k<pairCount;k++)if(pairs[k].a==a&&pairs[k].b==b)break;
        if(k==pairCount){if(pairCount>=MAX_ITEMS)return 5;pairs[pairCount].a=a;pairs[pairCount].b=b;pairs[pairCount].count=0;pairCount++;}pairs[k].count++;
    }
    std::cout<<"product_a\tproduct_b\tpair_count\ta_count\tb_count\ttransactions\tsupport\tconfidence_a\tlift_a\tconfidence_b\tlift_b\n";
    for(int i=0;i<pairCount;i++){int ac=0,bc=0;for(int p=0;p<productCount;p++){if(products[p].id==pairs[i].a)ac=products[p].count;if(products[p].id==pairs[i].b)bc=products[p].count;}
        if(!transactionCount||!ac||!bc)continue;
        double support=(double)pairs[i].count/transactionCount;
        double confidenceA=(double)pairs[i].count/ac;
        double confidenceB=(double)pairs[i].count/bc;
        double liftA=confidenceA/((double)bc/transactionCount),liftB=confidenceB/((double)ac/transactionCount);
        if(support>=minSupport&&(confidenceA>=minConfidence||confidenceB>=minConfidence))
            std::cout<<pairs[i].a<<'\t'<<pairs[i].b<<'\t'<<pairs[i].count<<'\t'<<ac<<'\t'<<bc<<'\t'<<transactionCount<<'\t'<<support<<'\t'<<confidenceA<<'\t'<<liftA<<'\t'<<confidenceB<<'\t'<<liftB<<'\n';}
}
