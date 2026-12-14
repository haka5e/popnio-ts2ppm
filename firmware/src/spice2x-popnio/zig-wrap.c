#include <windows.h>
#include <wchar.h>
#include <stdlib.h>
// zig-<sub>.exe args...  ->  zig.exe <sub> args...
int wmain(void) {
    wchar_t self[MAX_PATH]; GetModuleFileNameW(0, self, MAX_PATH);
    wchar_t *b = wcsrchr(self, L'\\'); b = b ? b + 1 : self; wchar_t sub[64]; wcsncpy(sub, b + 4, 63); sub[63] = 0; wchar_t *dot = wcsrchr(sub, L'.'); if (dot) *dot = 0;
    wchar_t *cl = GetCommandLineW();
    if (*cl == L'"') { cl++; while (*cl && *cl != L'"') cl++; if (*cl) cl++; } else while (*cl && *cl != L' ' && *cl != L'\t') cl++;
    size_t n = wcslen(cl) + 256; wchar_t *cmd = (wchar_t *)malloc(n * sizeof(wchar_t));
    const wchar_t *extra = (!wcscmp(sub, L"cc") || !wcscmp(sub, L"c++")) ? L" -target x86_64-windows-gnu" : L"";
    swprintf(cmd, n, L"\"E:/zigtool/pkg/ziglang/zig.exe\" %ls%ls%ls", sub, extra, cl);
    STARTUPINFOW si = { sizeof si }; PROCESS_INFORMATION pi;
    if (!CreateProcessW(0, cmd, 0, 0, TRUE, 0, 0, 0, &si, &pi)) return 127;
    WaitForSingleObject(pi.hProcess, INFINITE); DWORD code = 1; GetExitCodeProcess(pi.hProcess, &code); return (int)code;
}
