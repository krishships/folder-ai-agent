Application binary interface. Source: https://en.wikipedia.org/wiki/Application_binary_interface
An application binary interface is an interface exposed by software that is defined for in-process machine code access. There is no portable C++ ABI: even on the same operating system, different compilers may use different ABIs. As a result, each implementation has its own ABI; even on the same architecture and operating system, two object files end up having different ABIs if linked to standard libraries with incompatible ABIs.

Topics of Application binary interface: abi, system, abis, interface, library, code, function, different.

An API defines an interface at the source code level, before compilation, whereas an ABI defines an interface to compiled code. The target system must provide any required libraries, and there may be other prerequisites.

Interface aspects covered by an ABI include: In the case of a complete operating system ABI, the binary format of object files, program libraries, etc. An embedded ABI, used on an embedded operating system, specifies aspects such as file formats, data types, register usage, stack frame organization, and function parameter passing of an embedded software program.

Even though the new library supports both ABIs, users still had to make a choice between the old ABI and the new ABI, as this determines what precompiled libraries their programs can be linked to.

The Linux Standard Base specifications, for example, includes details about what the symbol tables of certain libraries should contain, what API they correspond to, and that SysV ABI should be used. Application Binary Interface for the ARM Architecture
