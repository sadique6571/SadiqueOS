// SadiqueOS x64 UEFI preflight. Only read PCI configuration via firmware.
#include <stdint.h>
#include <stddef.h>
typedef uint64_t Status;
typedef uint16_t Char;
typedef struct Console Console;
struct Console {
    void *reset;
    Status (*print)(Console *, const Char *);
    void *unused[4];
    Status (*clear)(Console *);
};
typedef struct Input Input;
struct Input {
    void *reset;
    Status (*read)(Input *, uint16_t *);
    void *ready;
};
typedef struct {
    uint8_t header[24];
    void *first[6];
    Status (*free_pool)(void *);
    void *events[2];
    Status (*wait)(size_t, void **, size_t *);
    void *other[6];
    Status (*protocol)(void *, const void *, void **);
    void *more[19];
    Status (*handles)(int, const void *, void *, size_t *, void ***);
} Boot;
typedef struct {
    uint8_t header[24];
    Char *vendor;
    uint32_t revision;
    void *input_handle;
    Input *input;
    void *output_handle;
    Console *output;
    void *error_handle, *error_output, *runtime;
    Boot *boot;
} System;
typedef struct Pci Pci;
struct Pci {
    void *poll_mem, *poll_io, *mem_read, *mem_write, *io_read, *io_write;
    Status (*read)(Pci *, int, uint32_t, size_t, void *);
};
_Static_assert(offsetof(Boot,handles)==312 && offsetof(System,boot)==96,"UEFI x64 layout");
static const uint32_t pci_guid[4]={0x4cf5b200,0x4ca568b8,0x3eb2ec9e,0x9a02503f};
static const void *volatile pci_id=pci_guid;
static void pause_screen(System *s) {
    size_t index;
    uint16_t key[2];
    s->output->print(s->output,L"\r\nPress a key to continue...\r\n");
    while (!s->boot->wait(1,&s->input->ready,&index))
        if (!s->input->read(s->input,key)) break;
}
static void hex(Char *out, unsigned value, int digits) {
    while (digits) {
        out[--digits]=L"0123456789ABCDEF"[value&15];
        value>>=4;
    }
}
Status efi_main(void *image, System *s) {
    (void)image;
    Boot *b=s->boot;
    Console *c=s->output;
    void **list=0;
    size_t count=0, rows=0;
    c->clear(c);
    c->print(c,L"SadiqueOS   /   PC inventory   /   x64 UEFI\r\n\r\nFirmware: ");
    if (s->vendor) c->print(c,s->vendor);
    c->print(c,L"\r\nPCI ID      Class   Device group\r\n");
    if (b->handles(2,pci_id,0,&count,&list)) {
        c->print(c,L"PCI enumeration unavailable.\r\n");
    } else {
        for (size_t i=0;i<count;i++) {
            Pci *pci=0;
            uint32_t cfg[3];
            if (b->protocol(list[i],pci_id,(void **)&pci) ||
                pci->read(pci,2,0,3,cfg)) continue;
            unsigned cls=cfg[2]>>16;
            const Char *name;
            switch(cls>>8) {
                case 1: name=L"Storage"; break;
                case 2: name=L"Network"; break;
                case 3: name=L"Display"; break;
                case 4: name=L"Multimedia"; break;
                case 12: name=L"Serial bus"; break;
                default: continue;
            }
            if (rows && rows%12==0) pause_screen(s);
            Char line[]=L"0000:0000   0000    ";
            hex(line,cfg[0],4);
            hex(line+5,cfg[0]>>16,4);
            hex(line+12,cls,4);
            c->print(c,line);
            c->print(c,name);
            c->print(c,L"\r\n");
            rows++;
        }
        if (list) b->free_pool(list);
        if (!rows) c->print(c,L"No matching devices reported.\r\n");
    }
    pause_screen(s);
    return 0;
}
