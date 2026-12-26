Data structure alignment. Source: https://en.wikipedia.org/wiki/Data_structure_alignment
Data structure alignment is the way data is arranged and accessed in computer memory. A memory access is said to be aligned when the data being accessed is n bytes long and the datum address is n-byte aligned. If the type short is stored in two bytes of memory then each member of the data structure depicted above would be 2-byte aligned.

Topics of Data structure alignment: aligned, structure, byte, bytes, data, memory, alignment, address.

Data structure alignment is the way data is arranged and accessed in computer memory. A memory address a is said to be n-byte aligned when a is a multiple of n (where n is a power of 2). A memory access is said to be aligned when the data being accessed is n bytes long and the datum address is n-byte aligned.

A memory pointer that refers to primitive data that is n bytes long is said to be aligned if it is only allowed to contain addresses that are n-byte aligned, otherwise it is said to be unaligned. It is also possible to tell most C and C++ compilers to "pack" the members of a structure to a certain level of alignment, e.g. "pack(2)" means align data members larger than a byte to a two-byte boundary so that any padding members are at most one byte long. For example, the padding to add to offset 0x59d for a 4-byte aligned structure is 3.

If the type short is stored in two bytes of memory then each member of the data structure depicted above would be 2-byte aligned. A long (four bytes) will be 4-byte aligned. A long (eight bytes) will be 8-byte aligned.

A double (eight bytes) will be 8-byte aligned. After compilation the data structure will be supplemented with padding bytes to ensure a proper alignment for each of its members: The alternative method of enforcing the MixedData structure to be aligned to a one byte boundary will cause the pre-processor to discard the pre-determined alignment of the structure members and thus no padding bytes would be inserted.
