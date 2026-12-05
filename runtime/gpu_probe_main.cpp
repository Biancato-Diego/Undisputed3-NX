#include <switch.h>
#include <EGL/egl.h>
#include <GLES2/gl2.h>
#include <algorithm>
#include <cstdarg>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <sys/stat.h>

namespace {
constexpr unsigned kTextureSize = 128;
FILE* log_file;

void Log(const char* format, ...) {
    if (!log_file) return;
    va_list args;
    va_start(args, format);
    std::vfprintf(log_file, format, args);
    va_end(args);
    std::fputc('\n', log_file);
    std::fflush(log_file);
}

struct Graphics {
    EGLDisplay display = EGL_NO_DISPLAY;
    EGLSurface surface = EGL_NO_SURFACE;
    EGLContext context = EGL_NO_CONTEXT;
    bool initialized = false;

    bool Initialize() {
        auto* window = nwindowGetDefault();
        if (!window) return false;
        display = eglGetDisplay(EGL_DEFAULT_DISPLAY);
        EGLint major = 0, minor = 0;
        if (display == EGL_NO_DISPLAY || !eglInitialize(display, &major, &minor)) return false;
        initialized = true;
        Log("EGL %d.%d initialized", major, minor);
        if (!eglBindAPI(EGL_OPENGL_ES_API)) return false;
        const EGLint attributes[] = {EGL_SURFACE_TYPE, EGL_WINDOW_BIT, EGL_RENDERABLE_TYPE,
            EGL_OPENGL_ES2_BIT, EGL_RED_SIZE, 8, EGL_GREEN_SIZE, 8, EGL_BLUE_SIZE, 8, EGL_NONE};
        EGLConfig config{};
        EGLint count = 0;
        if (!eglChooseConfig(display, attributes, &config, 1, &count) || count != 1) return false;
        surface = eglCreateWindowSurface(display, config, window, nullptr);
        if (surface == EGL_NO_SURFACE) return false;
        const EGLint context_attributes[] = {EGL_CONTEXT_CLIENT_VERSION, 2, EGL_NONE};
        context = eglCreateContext(display, config, EGL_NO_CONTEXT, context_attributes);
        return context != EGL_NO_CONTEXT && eglMakeCurrent(display, surface, surface, context);
    }
    ~Graphics() {
        if (!initialized) return;
        eglMakeCurrent(display, EGL_NO_SURFACE, EGL_NO_SURFACE, EGL_NO_CONTEXT);
        if (context != EGL_NO_CONTEXT) eglDestroyContext(display, context);
        if (surface != EGL_NO_SURFACE) eglDestroySurface(display, surface);
        eglTerminate(display);
    }
};

GLuint Compile(GLenum kind, const char* source) {
    const GLuint shader = glCreateShader(kind);
    if (!shader) return 0;
    glShaderSource(shader, 1, &source, nullptr);
    glCompileShader(shader);
    GLint success = GL_FALSE;
    glGetShaderiv(shader, GL_COMPILE_STATUS, &success);
    if (!success) {
        char message[512]{};
        glGetShaderInfoLog(shader, sizeof(message), nullptr, message);
        Log("GL shader failed %s", message);
        glDeleteShader(shader);
        return 0;
    }
    return shader;
}

GLuint BuildProgram(const char* fragment) {
    constexpr char vertex_source[] =
        "attribute vec2 position; varying mediump vec2 uv;"
        "void main(){uv=position*0.5+0.5; gl_Position=vec4(position,0.0,1.0);}";
    const GLuint vertex = Compile(GL_VERTEX_SHADER, vertex_source);
    const GLuint pixel = vertex ? Compile(GL_FRAGMENT_SHADER, fragment) : 0;
    GLuint program = pixel ? glCreateProgram() : 0;
    if (program) {
        glAttachShader(program, vertex);
        glAttachShader(program, pixel);
        glBindAttribLocation(program, 0, "position");
        glLinkProgram(program);
        GLint success = GL_FALSE;
        glGetProgramiv(program, GL_LINK_STATUS, &success);
        if (!success) {
            char message[512]{};
            glGetProgramInfoLog(program, sizeof(message), nullptr, message);
            Log("GL link failed %s", message);
            glDeleteProgram(program);
            program = 0;
        }
    }
    if (vertex) glDeleteShader(vertex);
    if (pixel) glDeleteShader(pixel);
    return program;
}

bool PixelNear(int x, int y, int red, int green, int blue) {
    GLubyte pixel[4]{};
    glReadPixels(x, y, 1, 1, GL_RGBA, GL_UNSIGNED_BYTE, pixel);
    Log("Pixel (%d,%d) = %u,%u,%u", x, y, pixel[0], pixel[1], pixel[2]);
    return std::abs(pixel[0] - red) <= 5 && std::abs(pixel[1] - green) <= 5 &&
           std::abs(pixel[2] - blue) <= 5;
}

bool Draw(Graphics& gpu) {
    const auto* renderer = glGetString(GL_RENDERER);
    if (!renderer) return false;
    const auto* name = reinterpret_cast<const char*>(renderer);
    Log("GL renderer %s", name);
    if (std::strstr(name, "llvmpipe") || std::strstr(name, "softpipe") ||
        std::strstr(name, "Software")) {
        Log("Software renderer selected");
        return false;
    }
    // Use two passes. Rasterize into an offscreen color texture, then sample
    // that texture through the drawable, as the game renderer will need to do.
    constexpr char pattern[] =
        "precision mediump float; varying mediump vec2 uv;"
        "void main(){"
        "vec3 a=uv.x<0.5 ? vec3(0.95,0.20,0.11) : vec3(0.98,0.67,0.15);"
        "vec3 b=uv.x<0.5 ? vec3(0.11,0.70,0.91) : vec3(0.54,0.37,0.94);"
        "vec3 c=uv.y<0.5 ? a : b;"
        "vec2 v=abs(uv-0.5);"
        "if(v.x<0.012 || v.y<0.012) c=vec3(0.95);"
        "if(v.x>0.46 || v.y>0.46) c=vec3(0.95);"
        "gl_FragColor=vec4(c,1.0);}";
    constexpr char textured[] =
        "precision mediump float; varying mediump vec2 uv; uniform sampler2D source;"
        "void main(){gl_FragColor=texture2D(source,uv);}";
    const GLuint first = BuildProgram(pattern);
    const GLuint second = BuildProgram(textured);
    if (!first || !second) return false;

    constexpr GLfloat corners[] = {-1,-1, 1,-1, -1,1, 1,1};
    GLuint vbo = 0, texture = 0, target = 0;
    glGenBuffers(1, &vbo);
    glBindBuffer(GL_ARRAY_BUFFER, vbo);
    glBufferData(GL_ARRAY_BUFFER, sizeof(corners), corners, GL_STATIC_DRAW);
    glVertexAttribPointer(0, 2, GL_FLOAT, GL_FALSE, 0, nullptr);
    glEnableVertexAttribArray(0);
    glGenTextures(1, &texture);
    glActiveTexture(GL_TEXTURE0);
    glBindTexture(GL_TEXTURE_2D, texture);
    glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_MIN_FILTER, GL_NEAREST);
    glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_MAG_FILTER, GL_NEAREST);
    glTexImage2D(GL_TEXTURE_2D, 0, GL_RGBA, kTextureSize, kTextureSize, 0, GL_RGBA, GL_UNSIGNED_BYTE, nullptr);
    glGenFramebuffers(1, &target);
    glBindFramebuffer(GL_FRAMEBUFFER, target);
    glFramebufferTexture2D(GL_FRAMEBUFFER, GL_COLOR_ATTACHMENT0, GL_TEXTURE_2D, texture, 0);
    const GLenum status = glCheckFramebufferStatus(GL_FRAMEBUFFER);
    if (status != GL_FRAMEBUFFER_COMPLETE) {
        Log("Offscreen framebuffer failed 0x%04X", status);
        return false;
    }
    glDisable(GL_DITHER);
    glViewport(0, 0, kTextureSize, kTextureSize);
    glUseProgram(first);
    glDrawArrays(GL_TRIANGLE_STRIP, 0, 4);
    if (!PixelNear(32, 32, 242, 51, 28) || !PixelNear(96, 96, 138, 94, 240)) return false;
    Log("Offscreen rasterization and readback PASS");

    glBindFramebuffer(GL_FRAMEBUFFER, 0);
    glUseProgram(second);
    glUniform1i(glGetUniformLocation(second, "source"), 0);
    eglSwapInterval(gpu.display, 1);
    PadState pad;
    padConfigureInput(1, HidNpadStyleSet_NpadStandard);
    padInitializeDefault(&pad);
    bool presented = false;
    while (appletMainLoop()) {
        padUpdate(&pad);
        if (presented && (padGetButtonsDown(&pad) & HidNpadButton_Plus)) break;
        EGLint width = 0, height = 0;
        if (!eglQuerySurface(gpu.display, gpu.surface, EGL_WIDTH, &width) ||
            !eglQuerySurface(gpu.display, gpu.surface, EGL_HEIGHT, &height) ||
            width < 16 || height < 16) return false;
        glViewport(0, 0, width, height);
        glClearColor(0.03f, 0.04f, 0.06f, 1.0f);
        glClear(GL_COLOR_BUFFER_BIT);
        const int side = std::min(width, height) * 3 / 4;
        const int x = (width - side) / 2, y = (height - side) / 2;
        glViewport(x, y, side, side);
        glDrawArrays(GL_TRIANGLE_STRIP, 0, 4);
        if (!presented && !PixelNear(x + side / 4, y + side / 4, 242, 51, 28)) return false;
        const auto error = glGetError();
        if (error != GL_NO_ERROR || !eglSwapBuffers(gpu.display, gpu.surface)) {
            Log("Present failed GL=%04X EGL=%04X", error, eglGetError());
            return false;
        }
        if (!presented) {
            Log("Textured window readback and eglSwapBuffers PASS (%d x %d)", width, height);
            presented = true;
        }
    }
    return presented;
}
}

int main() {
    mkdir("sdmc:/switch/ufc3-gpu", 0777);
    log_file = std::fopen("sdmc:/switch/ufc3-gpu/gpu.log", "w");
    Log("UFC3 GPU probe 0.1.0");
    bool passed = false;
    {
        Graphics gpu;
        if (gpu.Initialize()) {
            passed = Draw(gpu);
            if (!passed) Log("GPU probe FAIL GL/EGL 0x%04X/0x%04X", glGetError(), eglGetError());
        } else {
            Log("EGL initialization failed 0x%04X", eglGetError());
        }
    }
    if (log_file) std::fclose(log_file);
    if (!passed) {
        consoleInit(nullptr);
        std::puts("UFC3 - Teste GPU\nFalha grafica. Veja /switch/ufc3-gpu/gpu.log\n+ para sair.");
        PadState pad;
        padConfigureInput(1, HidNpadStyleSet_NpadStandard);
        padInitializeDefault(&pad);
        while (appletMainLoop()) {
            padUpdate(&pad);
            if (padGetButtonsDown(&pad) & HidNpadButton_Plus) break;
            consoleUpdate(nullptr);
        }
        consoleExit(nullptr);
    }
    return passed ? 0 : 1;
}
