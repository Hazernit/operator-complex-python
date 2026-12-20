// LaunchServices starts this arm64 executable. Replace it with the bundled
// Launcher so Finder and the Launcher observe one PID and the same exit code.
#import <Cocoa/Cocoa.h>
#include <unistd.h>

int main(int argc, char **argv) {
    @autoreleasepool {
        NSString *host = [[NSBundle mainBundle].resourcePath
            stringByAppendingPathComponent:@"Runtime/launcher/OperatorComplex.Launcher"];
        if (host != nil) {
            argv[0] = (char *)host.fileSystemRepresentation;
            execv(argv[0], argv);
        }
        if (argc == 1) {
            [NSApplication sharedApplication];
            NSAlert *alert = [[NSAlert alloc] init];
            alert.messageText = @"Не удалось открыть Operator Complex";
            alert.informativeText = @"Проверьте целостность DMG и повторно скопируйте всё приложение в папку «Программы».";
            [alert runModal];
        }
        return 1;
    }
}
