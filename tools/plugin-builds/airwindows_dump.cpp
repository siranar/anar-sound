// Writes the Airwindows registry (name, category, description, parameters and
// their defaults) as JSON, using the plugin's own registry code.
#include "AirwinRegistry.h"
#include <cstdio>
#include <string>

static std::string esc(const std::string &s)
{
    std::string o;
    for (unsigned char c : s)
    {
        if (c == '"' || c == '\\') { o += '\\'; o += c; }
        else if (c == '\n') o += "\\n";
        else if (c < 0x20) { char b[8]; snprintf(b, sizeof b, "\\u%04x", c); o += b; }
        else o += c;
    }
    return o;
}

int main()
{
    printf("[\n");
    bool first = true;
    for (auto &r : AirwinRegistry::registry)
    {
        auto p = r.generator();
        printf("%s{\"name\":\"%s\",\"category\":\"%s\",\"what\":\"%s\",\"params\":[", first ? "" : ",\n",
               esc(r.name).c_str(), esc(r.category).c_str(), esc(r.whatText).c_str());
        for (int i = 0; i < r.nParams; ++i)
        {
            char nm[256] = {0};
            p->getParameterName(i, nm);
            printf("%s{\"name\":\"%s\",\"default\":%.6g}", i ? "," : "", esc(nm).c_str(), p->getParameter(i));
        }
        printf("]}");
        first = false;
    }
    printf("\n]\n");
}
