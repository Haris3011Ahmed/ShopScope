// Weighted average costing: command line arguments are stock, average, quantity, unit cost.
#include <iostream>
#include <cstdlib>
int main(int argc,char**argv)
{   
    if(argc!=5)return 2;
    int stock=std::atoi(argv[1]),
    qty=std::atoi(argv[3]);
    double avg=std::atof(argv[2]),cost=std::atof(argv[4]);
    if(stock<0||qty<0||avg<0||cost<0)
        return 3;
    if(qty==0)
    std::cout<<avg;
    else if(stock==0)
    std::cout<<cost;
    else 
    std::cout<<(stock*avg+qty*cost)/(stock+qty);
    return 0;
}
