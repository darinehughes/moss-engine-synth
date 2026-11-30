/* MES portable Windows launcher. No Python installation lookup or global writes.
 *
 * Layout: Moss Engine Synth.exe, app/mes.py, runtime/python[w].exe.
 * --check, --help/-h and --export-* run hidden and synchronously, forwarding
 * stdout/stderr and the child exit code. Relative CLI paths retain caller cwd.
 * Normal / --silent GUI launches use pythonw with the release-root cwd.
 * All application arguments survive Windows command-line quoting exactly.
 */
#define WIN32_LEAN_AND_MEAN
#include <windows.h>
#include <shellapi.h>
#include <stdio.h>
#include <stdlib.h>
#include <wchar.h>

#define MAX_COMMAND_CHARS 32767

typedef struct {
    wchar_t *text;
    size_t length;
    size_t capacity;
} Command;

static int append_char(Command *command, wchar_t value)
{
    wchar_t *replacement;
    size_t capacity;
    if (command->length >= MAX_COMMAND_CHARS - 1) return 0;
    if (command->length + 2 > command->capacity) {
        capacity = command->capacity ? command->capacity * 2 : 256;
        if (capacity > MAX_COMMAND_CHARS) capacity = MAX_COMMAND_CHARS;
        replacement = (wchar_t *)realloc(command->text, capacity * sizeof(wchar_t));
        if (!replacement) return 0;
        command->text = replacement;
        command->capacity = capacity;
    }
    command->text[command->length++] = value;
    command->text[command->length] = L'\0';
    return 1;
}

static int append_slashes(Command *command, size_t count)
{
    while (count--) if (!append_char(command, L'\\')) return 0;
    return 1;
}

static int append_argument(Command *command, const wchar_t *argument)
{
    size_t slashes = 0;
    wchar_t value;
    if (command->length && !append_char(command, L' ')) return 0;
    if (!append_char(command, L'"')) return 0;
    for (;;) {
        value = *argument++;
        if (value == L'\\') {
            ++slashes;
            continue;
        }
        /* A quote consumes one extra escape; a closing quote doubles every
           trailing backslash. Other characters preserve backslashes verbatim. */
        if (value == L'"' || value == L'\0') {
            if (!append_slashes(command, slashes * 2 + (value == L'"'))) return 0;
        } else if (!append_slashes(command, slashes)) return 0;
        slashes = 0;
        if (!value) break;
        if (!append_char(command, value)) return 0;
    }
    return append_char(command, L'"');
}

static wchar_t *module_directory(void)
{
    DWORD count, capacity = 512;
    wchar_t *path, *separator;
    for (;;) {
        path = (wchar_t *)calloc(capacity, sizeof(wchar_t));
        if (!path) return NULL;
        count = GetModuleFileNameW(NULL, path, capacity);
        if (!count) { free(path); return NULL; }
        if (count < capacity) break;
        free(path);
        if (capacity == 32768) return NULL;
        capacity = capacity < 16384 ? capacity * 2 : 32768;
    }
    separator = wcsrchr(path, L'\\');
    if (!separator) { free(path); return NULL; }
    if (separator == path + 2 && path[1] == L':') separator[1] = L'\0';
    else *separator = L'\0';
    return path;
}

static wchar_t *join_path(const wchar_t *directory, const wchar_t *relative)
{
    size_t left = wcslen(directory), right = wcslen(relative);
    int slash = left && directory[left - 1] != L'\\';
    wchar_t *path = (wchar_t *)malloc((left + right + slash + 1) * sizeof(wchar_t));
    if (!path) return NULL;
    memcpy(path, directory, left * sizeof(wchar_t));
    if (slash) path[left++] = L'\\';
    memcpy(path + left, relative, (right + 1) * sizeof(wchar_t));
    return path;
}

static int is_file(const wchar_t *path)
{
    DWORD attributes = GetFileAttributesW(path);
    return attributes != INVALID_FILE_ATTRIBUTES && !(attributes & FILE_ATTRIBUTE_DIRECTORY);
}

static void write_error(const wchar_t *message)
{
    HANDLE stream = GetStdHandle(STD_ERROR_HANDLE);
    DWORD written;
    int bytes = WideCharToMultiByte(CP_UTF8, 0, message, -1, NULL, 0, NULL, NULL);
    char *utf8;
    if (!stream || stream == INVALID_HANDLE_VALUE || bytes <= 0) return;
    utf8 = (char *)malloc((size_t)bytes);
    if (!utf8) return;
    if (WideCharToMultiByte(CP_UTF8, 0, message, -1, utf8, bytes, NULL, NULL)) {
        WriteFile(stream, utf8, (DWORD)bytes - 1, &written, NULL);
        WriteFile(stream, "\r\n", 2, &written, NULL);
    }
    free(utf8);
}

static int fail(int headless, const wchar_t *reason, DWORD system_error)
{
    wchar_t message[4096];
    _snwprintf_s(message, _countof(message), _TRUNCATE,
        L"Moss Engine Synth could not start.\n\n%ls\n\nKeep the app and runtime folders beside this executable. Windows error: %lu.",
        reason, system_error);
    if (headless) write_error(message);
    else MessageBoxW(NULL, message, L"Moss Engine Synth", MB_OK | MB_ICONERROR);
    return 2;
}

static int is_headless(int count, wchar_t **arguments)
{
    int index;
    for (index = 1; index < count; ++index) {
        if (!wcscmp(arguments[index], L"--check") || !wcscmp(arguments[index], L"--help") ||
            !wcscmp(arguments[index], L"-h") || !wcsncmp(arguments[index], L"--export", 8)) return 1;
    }
    return 0;
}

static HANDLE inherited_stream(DWORD identifier, DWORD access)
{
    HANDLE original = GetStdHandle(identifier), duplicate = NULL;
    SECURITY_ATTRIBUTES security = { sizeof(SECURITY_ATTRIBUTES), NULL, TRUE };
    if (original && original != INVALID_HANDLE_VALUE &&
        DuplicateHandle(GetCurrentProcess(), original, GetCurrentProcess(), &duplicate,
                        0, TRUE, DUPLICATE_SAME_ACCESS)) return duplicate;
    return CreateFileW(L"NUL", access, FILE_SHARE_READ | FILE_SHARE_WRITE, &security,
                       OPEN_EXISTING, FILE_ATTRIBUTE_NORMAL, NULL);
}

static int set_environment(const wchar_t *directory)
{
    wchar_t *tcl = join_path(directory, L"runtime\\tcl\\tcl8.6");
    wchar_t *tk = join_path(directory, L"runtime\\tcl\\tk8.6");
    int result = tcl && tk && SetEnvironmentVariableW(L"TCL_LIBRARY", tcl) &&
        SetEnvironmentVariableW(L"TK_LIBRARY", tk) &&
        SetEnvironmentVariableW(L"PYTHONDONTWRITEBYTECODE", L"1") &&
        SetEnvironmentVariableW(L"OPENBLAS_NUM_THREADS", L"1") &&
        SetEnvironmentVariableW(L"OMP_NUM_THREADS", L"1") &&
        SetEnvironmentVariableW(L"MKL_NUM_THREADS", L"1");
    free(tcl);
    free(tk);
    return result;
}

int WINAPI wWinMain(HINSTANCE instance, HINSTANCE previous, PWSTR raw_command, int show)
{
    int count = 0, headless, index, result = 2;
    DWORD error, child_status = 2;
    wchar_t **arguments = CommandLineToArgvW(GetCommandLineW(), &count);
    wchar_t *directory = NULL, *interpreter = NULL, *script = NULL;
    Command command = { NULL, 0, 0 };
    STARTUPINFOW startup = { sizeof(STARTUPINFOW) };
    PROCESS_INFORMATION process = { 0 };
    HANDLE streams[3] = { NULL, NULL, NULL };
    (void)instance; (void)previous; (void)raw_command; (void)show;
    if (!arguments) return fail(1, L"Windows could not read the command line.", GetLastError());
    headless = is_headless(count, arguments);
    if (headless) SetErrorMode(SEM_FAILCRITICALERRORS | SEM_NOGPFAULTERRORBOX | SEM_NOOPENFILEERRORBOX);
    directory = module_directory();
    if (!directory) { result = fail(headless, L"The application directory could not be found.", GetLastError()); goto cleanup; }
    interpreter = join_path(directory, headless ? L"runtime\\python.exe" : L"runtime\\pythonw.exe");
    script = join_path(directory, L"app\\mes.py");
    if (!interpreter || !script) { result = fail(headless, L"Not enough memory to build application paths.", ERROR_NOT_ENOUGH_MEMORY); goto cleanup; }
    if (!is_file(interpreter)) { result = fail(headless, L"The bundled Python runtime is missing or incomplete.", ERROR_FILE_NOT_FOUND); goto cleanup; }
    if (!is_file(script)) { result = fail(headless, L"The app/mes.py entry point is missing.", ERROR_FILE_NOT_FOUND); goto cleanup; }
    if (!set_environment(directory)) { result = fail(headless, L"The private runtime environment could not be prepared.", GetLastError()); goto cleanup; }
    if (!append_argument(&command, interpreter) || !append_argument(&command, L"-I") ||
        !append_argument(&command, L"-B") || !append_argument(&command, script)) {
        result = fail(headless, L"The command line is too long or memory is unavailable.", ERROR_INVALID_PARAMETER); goto cleanup;
    }
    for (index = 1; index < count; ++index) {
        if (!append_argument(&command, arguments[index])) {
            result = fail(headless, L"The command line exceeds the Windows length limit.", ERROR_INVALID_PARAMETER); goto cleanup;
        }
    }
    if (headless) {
        streams[0] = inherited_stream(STD_INPUT_HANDLE, GENERIC_READ);
        streams[1] = inherited_stream(STD_OUTPUT_HANDLE, GENERIC_WRITE);
        streams[2] = inherited_stream(STD_ERROR_HANDLE, GENERIC_WRITE);
        for (index = 0; index < 3; ++index) {
            if (!streams[index] || streams[index] == INVALID_HANDLE_VALUE) {
                result = fail(1, L"The diagnostic streams could not be prepared.", GetLastError()); goto cleanup;
            }
        }
        startup.dwFlags = STARTF_USESTDHANDLES;
        startup.hStdInput = streams[0]; startup.hStdOutput = streams[1]; startup.hStdError = streams[2];
    }
    if (!CreateProcessW(interpreter, command.text, NULL, NULL, headless,
                        headless ? CREATE_NO_WINDOW : 0, NULL,
                        headless ? NULL : directory, &startup, &process)) {
        error = GetLastError();
        result = fail(headless, L"Windows could not launch the bundled interpreter.", error); goto cleanup;
    }
    CloseHandle(process.hThread);
    if (headless) {
        if (WaitForSingleObject(process.hProcess, INFINITE) != WAIT_OBJECT_0 ||
            !GetExitCodeProcess(process.hProcess, &child_status)) {
            result = fail(1, L"The diagnostic process did not return an exit status.", GetLastError());
        } else result = (int)child_status;
    } else result = 0;
    CloseHandle(process.hProcess);
cleanup:
    for (index = 0; index < 3; ++index) {
        if (streams[index] && streams[index] != INVALID_HANDLE_VALUE) CloseHandle(streams[index]);
    }
    free(command.text); free(script); free(interpreter); free(directory);
    LocalFree(arguments);
    return result;
}
