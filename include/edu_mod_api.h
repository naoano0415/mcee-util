#pragma once

// MCEE Util ModMenu API (v3 - fully backward-compatible with EducationDLL v1 & v2)
//
// Provides maximum flexibility for UWP Minecraft Education mod configuration menus:
//   Mode A: Classic declarative C/C++ callbacks (EduMod_RegisterConfig + EduMod_SaveConfig)
//           v1: Category, Bool, Int, Float, String, Choice, FilePath, Button
//           v2: IntSlider, FloatSlider, Color, Keybind, Multiline, InfoText, Separator
//           v3: Toggle, Segmented, Password, StringList, KeyValueMap, JsonEditor,
//               ImagePicker, ProgressBar, Badge, CollapsibleStart/End, CustomHtml,
//               SetControlMeta (JSON), SetVisibleWhen (expression)
//   Mode B: Full JSON UI Schema (EduMod_GetMenuSchema)
//           Return tabs, grids, cards, forms, custom HTML, dynamic visibility rules,
//           regex validation, tooltips, units, presets, and arbitrary metadata as JSON.
//   Mode C: Bidirectional Command Bridge (EduMod_HandleCommand)
//           Receive arbitrary commands + JSON payloads from buttons or custom HTML UI
//           and return structured JSON responses in real time.
//   Mode D: Custom Native Win32 Window (EduMod_OpenConfigWindow)
//           Open your own Win32/ImGui/WebView dialog when preferred.
//
// IMPORTANT FOR DLL AUTHORS:
//   The host loads API-enabled DLLs in an isolated process to query metadata and settings.
//   In DllMain(DLL_PROCESS_ATTACH), call EduMod_IsOptionHost() and skip game hooking /
//   background threads when it returns non-zero!

#include <windows.h>
#include <stdint.h>
#include <stddef.h>

#ifdef __cplusplus
#include <cstring>
#include <cwchar>
#include <string>
#include <vector>
#endif

#define EDUMOD_API_VERSION 3u
#define EDUMOD_OPTION_HOST_ENV L"EDUDLL_OPTION_HOST"
#define MCEE_MODMENU_HOST_ENV  L"MCEE_MODMENU_HOST"

#define EDUMOD_FLAG_NONE           0u
#define EDUMOD_FLAG_HAS_CONFIG     (1u << 0)
#define EDUMOD_FLAG_CUSTOM_DIALOG  (1u << 1)
#define EDUMOD_FLAG_JSON_SCHEMA    (1u << 2)
#define EDUMOD_FLAG_HAS_COMMANDS   (1u << 3)
#define EDUMOD_FLAG_HAS_PRESETS    (1u << 4)
#define EDUMOD_FLAG_LIVE_RELOAD    (1u << 5)

// InfoText banner styles
#define EDUMOD_INFO_NOTE    0
#define EDUMOD_INFO_TIP     1
#define EDUMOD_INFO_WARNING 2
#define EDUMOD_INFO_ERROR   3

// Badge styles
#define EDUMOD_BADGE_NEUTRAL 0
#define EDUMOD_BADGE_ACCENT  1
#define EDUMOD_BADGE_SUCCESS 2
#define EDUMOD_BADGE_WARNING 3
#define EDUMOD_BADGE_DANGER  4

#ifndef EDUMOD_EXPORT
#ifdef __cplusplus
#define EDUMOD_EXPORT extern "C" __declspec(dllexport)
#else
#define EDUMOD_EXPORT __declspec(dllexport)
#endif
#endif

// Exported symbol names
#define EDUMOD_SYM_GET_INFO           "EduMod_GetInfo"
#define EDUMOD_SYM_GET_INFO_EX        "EduMod_GetInfoEx"
#define EDUMOD_SYM_GET_MENU_SCHEMA    "EduMod_GetMenuSchema"
#define EDUMOD_SYM_REGISTER_CONFIG    "EduMod_RegisterConfig"
#define EDUMOD_SYM_SAVE_CONFIG        "EduMod_SaveConfig"
#define EDUMOD_SYM_ON_ACTION          "EduMod_OnAction"
#define EDUMOD_SYM_RESET_CONFIG       "EduMod_ResetConfig"
#define EDUMOD_SYM_OPEN_CONFIG_WINDOW "EduMod_OpenConfigWindow"
#define EDUMOD_SYM_HANDLE_COMMAND     "EduMod_HandleCommand"
#define EDUMOD_SYM_VALIDATE_CONFIG    "EduMod_ValidateConfig"
#define EDUMOD_SYM_GET_PRESETS        "EduMod_GetPresets"
#define EDUMOD_SYM_APPLY_PRESET       "EduMod_ApplyPreset"
#define EDUMOD_SYM_EXPORT_CONFIG      "EduMod_ExportConfig"
#define EDUMOD_SYM_IMPORT_CONFIG      "EduMod_ImportConfig"

// Returns 1 if the DLL is currently loaded by MCEE Util / EducationDLL option host.
static inline int EduMod_IsOptionHost(void) {
    wchar_t buf[8];
    DWORD len = GetEnvironmentVariableW(EDUMOD_OPTION_HOST_ENV, buf, 8);
    if (len == 1 && buf[0] == L'1') return 1;
    len = GetEnvironmentVariableW(MCEE_MODMENU_HOST_ENV, buf, 8);
    return (len == 1 && buf[0] == L'1') ? 1 : 0;
}

#ifdef __cplusplus
extern "C" {
#endif

// ABI-identical to v1 & v2 EduModInfo
typedef struct EduModInfo {
    uint32_t structSize;
    uint32_t apiVersion;
    wchar_t id[64];
    wchar_t name[128];
    wchar_t version[32];
    wchar_t author[128];
    wchar_t description[512];
    wchar_t homepage[256];
    wchar_t iconPath[512];
    uint32_t flags;
} EduModInfo;

typedef struct EduModConfigHost {
    uint32_t structSize;
    uint32_t apiVersion;

    // --- v1 callbacks ---
    void (WINAPI* addCategory)(void* ctx, const wchar_t* title);
    void (WINAPI* addBool)(void* ctx, const wchar_t* key, const wchar_t* label, const wchar_t* description, int currentValue);
    void (WINAPI* addInt)(void* ctx, const wchar_t* key, const wchar_t* label, const wchar_t* description, int currentValue, int minValue, int maxValue, int step);
    void (WINAPI* addFloat)(void* ctx, const wchar_t* key, const wchar_t* label, const wchar_t* description, double currentValue, double minValue, double maxValue, double step);
    void (WINAPI* addString)(void* ctx, const wchar_t* key, const wchar_t* label, const wchar_t* description, const wchar_t* currentValue, int maxLen);
    void (WINAPI* addChoice)(void* ctx, const wchar_t* key, const wchar_t* label, const wchar_t* description, int currentIndex, const wchar_t* const* options, int optionCount);
    void (WINAPI* addFilePath)(void* ctx, const wchar_t* key, const wchar_t* label, const wchar_t* description, const wchar_t* currentValue, const wchar_t* filter, int isFolder);
    void (WINAPI* addButton)(void* ctx, const wchar_t* actionKey, const wchar_t* label, const wchar_t* description, const wchar_t* buttonText);

    // --- v2 callbacks ---
    void (WINAPI* addIntSlider)(void* ctx, const wchar_t* key, const wchar_t* label, const wchar_t* description, int currentValue, int minValue, int maxValue, int step);
    void (WINAPI* addFloatSlider)(void* ctx, const wchar_t* key, const wchar_t* label, const wchar_t* description, double currentValue, double minValue, double maxValue, double step);
    void (WINAPI* addColor)(void* ctx, const wchar_t* key, const wchar_t* label, const wchar_t* description, uint32_t currentColor, int includeAlpha);
    void (WINAPI* addKeybind)(void* ctx, const wchar_t* key, const wchar_t* label, const wchar_t* description, int currentVkCode);
    void (WINAPI* addMultiline)(void* ctx, const wchar_t* key, const wchar_t* label, const wchar_t* description, const wchar_t* currentValue, int maxLen, int heightLines);
    void (WINAPI* addInfoText)(void* ctx, const wchar_t* title, const wchar_t* text, int style);
    void (WINAPI* addSeparator)(void* ctx);

    // --- v3 callbacks (appended for ABI backward compatibility) ---
    void (WINAPI* addToggle)(void* ctx, const wchar_t* key, const wchar_t* label, const wchar_t* description, int currentValue, const wchar_t* onText, const wchar_t* offText);
    void (WINAPI* addSegmented)(void* ctx, const wchar_t* key, const wchar_t* label, const wchar_t* description, int currentIndex, const wchar_t* const* options, int optionCount);
    void (WINAPI* addPassword)(void* ctx, const wchar_t* key, const wchar_t* label, const wchar_t* description, const wchar_t* currentValue, int maxLen);
    // String list encoded as JSON array string, e.g. L"[\"a\",\"b\"]"
    void (WINAPI* addStringList)(void* ctx, const wchar_t* key, const wchar_t* label, const wchar_t* description, const wchar_t* currentJsonArray, const wchar_t* placeholder);
    // Key-value map encoded as JSON object string, e.g. L"{\"k\":\"v\"}"
    void (WINAPI* addKeyValueMap)(void* ctx, const wchar_t* key, const wchar_t* label, const wchar_t* description, const wchar_t* currentJsonObject);
    // Raw JSON editor with syntax validation
    void (WINAPI* addJsonEditor)(void* ctx, const wchar_t* key, const wchar_t* label, const wchar_t* description, const wchar_t* currentJson, int heightLines);
    // Image file picker with live thumbnail preview
    void (WINAPI* addImagePicker)(void* ctx, const wchar_t* key, const wchar_t* label, const wchar_t* description, const wchar_t* currentPath);
    // Read-only progress bar (0..100)
    void (WINAPI* addProgressBar)(void* ctx, const wchar_t* label, const wchar_t* statusText, double percent);
    // Read-only status badge
    void (WINAPI* addBadge)(void* ctx, const wchar_t* label, const wchar_t* badgeText, int style);
    // Collapsible accordion group
    void (WINAPI* addCollapsibleStart)(void* ctx, const wchar_t* id, const wchar_t* title, int defaultOpen);
    void (WINAPI* addCollapsibleEnd)(void* ctx);
    // Arbitrary sandboxed HTML block rendered inside the Mod Menu
    void (WINAPI* addCustomHtml)(void* ctx, const wchar_t* key, const wchar_t* htmlContent, int heightPx);
    // Attach extra JSON metadata to the most recently added control or specified key
    // Supported keys: "unit", "placeholder", "tooltip", "tab", "width", "inline", "regex", "errorMsg", "badge", "disabled"
    void (WINAPI* setControlMeta)(void* ctx, const wchar_t* key, const wchar_t* metaJson);
    // Dynamic conditional visibility rule (e.g. "enabled == true && mode != 0")
    void (WINAPI* setVisibleWhen)(void* ctx, const wchar_t* key, const wchar_t* expression);
} EduModConfigHost;

typedef struct EduModConfigValues {
    uint32_t structSize;
    uint32_t apiVersion;
    void* ctx;

    // --- v1 getters ---
    int (WINAPI* getBool)(void* ctx, const wchar_t* key, int defaultValue);
    int (WINAPI* getInt)(void* ctx, const wchar_t* key, int defaultValue);
    double (WINAPI* getFloat)(void* ctx, const wchar_t* key, double defaultValue);
    int (WINAPI* getString)(void* ctx, const wchar_t* key, wchar_t* outBuf, int outBufCap);
    int (WINAPI* getChoice)(void* ctx, const wchar_t* key, int defaultValue);

    // --- v2 getters ---
    uint32_t (WINAPI* getColor)(void* ctx, const wchar_t* key, uint32_t defaultColor);
    int (WINAPI* getKeybind)(void* ctx, const wchar_t* key, int defaultVkCode);

    // --- v3 getters ---
    // Returns all submitted config values serialized as a UTF-16 JSON object.
    int (WINAPI* getRawJson)(void* ctx, wchar_t* outBuf, int outBufCap);
} EduModConfigValues;

// Exported function pointer typedefs
typedef int (WINAPI* EduMod_GetInfoFn)(EduModInfo* outInfo);
typedef int (WINAPI* EduMod_GetInfoExFn)(wchar_t* outJson, int outJsonCap);
typedef int (WINAPI* EduMod_GetMenuSchemaFn)(wchar_t* outJson, int outJsonCap);
typedef int (WINAPI* EduMod_RegisterConfigFn)(const EduModConfigHost* host, void* hostCtx);
typedef int (WINAPI* EduMod_SaveConfigFn)(const EduModConfigValues* values, wchar_t* outErrorMsg, int outErrorMsgCap);
typedef int (WINAPI* EduMod_OnActionFn)(const wchar_t* actionKey, HWND parentHwnd, wchar_t* outMessage, int outMessageCap);
typedef int (WINAPI* EduMod_ResetConfigFn)(wchar_t* outErrorMsg, int outErrorMsgCap);
typedef int (WINAPI* EduMod_OpenConfigWindowFn)(HWND parentHwnd, const wchar_t* modsDir);
typedef int (WINAPI* EduMod_HandleCommandFn)(const wchar_t* command, const wchar_t* payloadJson, wchar_t* outResponseJson, int outResponseJsonCap);
typedef int (WINAPI* EduMod_ValidateConfigFn)(const wchar_t* valuesJson, wchar_t* outErrorsJson, int outErrorsJsonCap);
typedef int (WINAPI* EduMod_GetPresetsFn)(wchar_t* outJson, int outJsonCap);
typedef int (WINAPI* EduMod_ApplyPresetFn)(const wchar_t* presetId, wchar_t* outErrorMsg, int outErrorMsgCap);
typedef int (WINAPI* EduMod_ExportConfigFn)(wchar_t* outJson, int outJsonCap);
typedef int (WINAPI* EduMod_ImportConfigFn)(const wchar_t* jsonStr, wchar_t* outErrorMsg, int outErrorMsgCap);

#ifdef __cplusplus
} // extern "C"

namespace edumod {

template <size_t N>
inline void CopyWide(wchar_t (&dst)[N], const wchar_t* src) {
    if (!src) { dst[0] = L'\0'; return; }
    wcsncpy_s(dst, N, src, _TRUNCATE);
}

inline void CopyWideBuf(wchar_t* dst, int dstCap, const wchar_t* src) {
    if (!dst || dstCap <= 0) return;
    if (!src) { dst[0] = L'\0'; return; }
    wcsncpy_s(dst, static_cast<size_t>(dstCap), src, _TRUNCATE);
}

class ConfigBuilder {
public:
    ConfigBuilder(const EduModConfigHost* host, void* ctx)
        : host_(host), ctx_(ctx) {}

    void Category(const wchar_t* title) const {
        if (host_ && host_->addCategory) host_->addCategory(ctx_, title);
    }
    void Bool(const wchar_t* key, const wchar_t* label, const wchar_t* desc, bool value) const {
        if (host_ && host_->addBool) host_->addBool(ctx_, key, label, desc, value ? 1 : 0);
    }
    void Toggle(const wchar_t* key, const wchar_t* label, const wchar_t* desc, bool value,
                const wchar_t* onText = L"ON", const wchar_t* offText = L"OFF") const {
        if (HasField(offsetof(EduModConfigHost, addToggle)) && host_->addToggle)
            host_->addToggle(ctx_, key, label, desc, value ? 1 : 0, onText, offText);
        else
            Bool(key, label, desc, value);
    }
    void Int(const wchar_t* key, const wchar_t* label, const wchar_t* desc, int value, int minVal, int maxVal, int step = 1) const {
        if (host_ && host_->addInt) host_->addInt(ctx_, key, label, desc, value, minVal, maxVal, step);
    }
    void IntSlider(const wchar_t* key, const wchar_t* label, const wchar_t* desc, int value, int minVal, int maxVal, int step = 1) const {
        if (HasField(offsetof(EduModConfigHost, addIntSlider)) && host_->addIntSlider)
            host_->addIntSlider(ctx_, key, label, desc, value, minVal, maxVal, step);
        else
            Int(key, label, desc, value, minVal, maxVal, step);
    }
    void Float(const wchar_t* key, const wchar_t* label, const wchar_t* desc, double value, double minVal, double maxVal, double step = 0.1) const {
        if (host_ && host_->addFloat) host_->addFloat(ctx_, key, label, desc, value, minVal, maxVal, step);
    }
    void FloatSlider(const wchar_t* key, const wchar_t* label, const wchar_t* desc, double value, double minVal, double maxVal, double step = 0.1) const {
        if (HasField(offsetof(EduModConfigHost, addFloatSlider)) && host_->addFloatSlider)
            host_->addFloatSlider(ctx_, key, label, desc, value, minVal, maxVal, step);
        else
            Float(key, label, desc, value, minVal, maxVal, step);
    }
    void String(const wchar_t* key, const wchar_t* label, const wchar_t* desc, const std::wstring& value, int maxLen = 512) const {
        if (host_ && host_->addString) host_->addString(ctx_, key, label, desc, value.c_str(), maxLen);
    }
    void Password(const wchar_t* key, const wchar_t* label, const wchar_t* desc, const std::wstring& value, int maxLen = 512) const {
        if (HasField(offsetof(EduModConfigHost, addPassword)) && host_->addPassword)
            host_->addPassword(ctx_, key, label, desc, value.c_str(), maxLen);
        else
            String(key, label, desc, value, maxLen);
    }
    void Multiline(const wchar_t* key, const wchar_t* label, const wchar_t* desc, const std::wstring& value, int maxLen = 4096, int heightLines = 4) const {
        if (HasField(offsetof(EduModConfigHost, addMultiline)) && host_->addMultiline)
            host_->addMultiline(ctx_, key, label, desc, value.c_str(), maxLen, heightLines);
        else
            String(key, label, desc, value, maxLen);
    }
    void Choice(const wchar_t* key, const wchar_t* label, const wchar_t* desc, int currentIndex, const std::vector<const wchar_t*>& options) const {
        if (host_ && host_->addChoice)
            host_->addChoice(ctx_, key, label, desc, currentIndex, options.data(), static_cast<int>(options.size()));
    }
    void Segmented(const wchar_t* key, const wchar_t* label, const wchar_t* desc, int currentIndex, const std::vector<const wchar_t*>& options) const {
        if (HasField(offsetof(EduModConfigHost, addSegmented)) && host_->addSegmented)
            host_->addSegmented(ctx_, key, label, desc, currentIndex, options.data(), static_cast<int>(options.size()));
        else
            Choice(key, label, desc, currentIndex, options);
    }
    void FilePath(const wchar_t* key, const wchar_t* label, const wchar_t* desc, const std::wstring& value, const wchar_t* filter = nullptr, bool isFolder = false) const {
        if (host_ && host_->addFilePath)
            host_->addFilePath(ctx_, key, label, desc, value.c_str(), filter, isFolder ? 1 : 0);
    }
    void ImagePicker(const wchar_t* key, const wchar_t* label, const wchar_t* desc, const std::wstring& value) const {
        if (HasField(offsetof(EduModConfigHost, addImagePicker)) && host_->addImagePicker)
            host_->addImagePicker(ctx_, key, label, desc, value.c_str());
        else
            FilePath(key, label, desc, value, L"Images (*.png;*.jpg;*.ico)");
    }
    void Button(const wchar_t* actionKey, const wchar_t* label, const wchar_t* desc, const wchar_t* buttonText) const {
        if (host_ && host_->addButton)
            host_->addButton(ctx_, actionKey, label, desc, buttonText);
    }
    void Color(const wchar_t* key, const wchar_t* label, const wchar_t* desc, uint32_t colorRgbOrArgb, bool includeAlpha = false) const {
        if (HasField(offsetof(EduModConfigHost, addColor)) && host_->addColor)
            host_->addColor(ctx_, key, label, desc, colorRgbOrArgb, includeAlpha ? 1 : 0);
    }
    void Keybind(const wchar_t* key, const wchar_t* label, const wchar_t* desc, int vkCode) const {
        if (HasField(offsetof(EduModConfigHost, addKeybind)) && host_->addKeybind)
            host_->addKeybind(ctx_, key, label, desc, vkCode);
    }
    void StringList(const wchar_t* key, const wchar_t* label, const wchar_t* desc, const wchar_t* jsonArray, const wchar_t* placeholder = L"値を入力...") const {
        if (HasField(offsetof(EduModConfigHost, addStringList)) && host_->addStringList)
            host_->addStringList(ctx_, key, label, desc, jsonArray, placeholder);
    }
    void KeyValueMap(const wchar_t* key, const wchar_t* label, const wchar_t* desc, const wchar_t* jsonObject) const {
        if (HasField(offsetof(EduModConfigHost, addKeyValueMap)) && host_->addKeyValueMap)
            host_->addKeyValueMap(ctx_, key, label, desc, jsonObject);
    }
    void JsonEditor(const wchar_t* key, const wchar_t* label, const wchar_t* desc, const wchar_t* jsonText, int heightLines = 6) const {
        if (HasField(offsetof(EduModConfigHost, addJsonEditor)) && host_->addJsonEditor)
            host_->addJsonEditor(ctx_, key, label, desc, jsonText, heightLines);
    }
    void ProgressBar(const wchar_t* label, const wchar_t* statusText, double percent) const {
        if (HasField(offsetof(EduModConfigHost, addProgressBar)) && host_->addProgressBar)
            host_->addProgressBar(ctx_, label, statusText, percent);
    }
    void Badge(const wchar_t* label, const wchar_t* badgeText, int style = EDUMOD_BADGE_ACCENT) const {
        if (HasField(offsetof(EduModConfigHost, addBadge)) && host_->addBadge)
            host_->addBadge(ctx_, label, badgeText, style);
    }
    void CollapsibleStart(const wchar_t* id, const wchar_t* title, bool defaultOpen = true) const {
        if (HasField(offsetof(EduModConfigHost, addCollapsibleStart)) && host_->addCollapsibleStart)
            host_->addCollapsibleStart(ctx_, id, title, defaultOpen ? 1 : 0);
    }
    void CollapsibleEnd() const {
        if (HasField(offsetof(EduModConfigHost, addCollapsibleEnd)) && host_->addCollapsibleEnd)
            host_->addCollapsibleEnd(ctx_);
    }
    void CustomHtml(const wchar_t* key, const wchar_t* htmlContent, int heightPx = 0) const {
        if (HasField(offsetof(EduModConfigHost, addCustomHtml)) && host_->addCustomHtml)
            host_->addCustomHtml(ctx_, key, htmlContent, heightPx);
    }
    void InfoText(const wchar_t* title, const wchar_t* text, int style = EDUMOD_INFO_NOTE) const {
        if (HasField(offsetof(EduModConfigHost, addInfoText)) && host_->addInfoText)
            host_->addInfoText(ctx_, title, text, style);
    }
    void Separator() const {
        if (HasField(offsetof(EduModConfigHost, addSeparator)) && host_->addSeparator)
            host_->addSeparator(ctx_);
    }
    void Meta(const wchar_t* key, const wchar_t* metaJson) const {
        if (HasField(offsetof(EduModConfigHost, setControlMeta)) && host_->setControlMeta)
            host_->setControlMeta(ctx_, key, metaJson);
    }
    void VisibleWhen(const wchar_t* key, const wchar_t* expression) const {
        if (HasField(offsetof(EduModConfigHost, setVisibleWhen)) && host_->setVisibleWhen)
            host_->setVisibleWhen(ctx_, key, expression);
    }

private:
    bool HasField(size_t offset) const {
        return host_ && host_->structSize >= offset + sizeof(void*);
    }
    const EduModConfigHost* host_;
    void* ctx_;
};

class ConfigReader {
public:
    explicit ConfigReader(const EduModConfigValues* values) : values_(values) {}

    bool Bool(const wchar_t* key, bool defaultValue = false) const {
        if (!values_ || !values_->getBool) return defaultValue;
        return values_->getBool(values_->ctx, key, defaultValue ? 1 : 0) != 0;
    }
    int Int(const wchar_t* key, int defaultValue = 0) const {
        if (!values_ || !values_->getInt) return defaultValue;
        return values_->getInt(values_->ctx, key, defaultValue);
    }
    double Float(const wchar_t* key, double defaultValue = 0.0) const {
        if (!values_ || !values_->getFloat) return defaultValue;
        return values_->getFloat(values_->ctx, key, defaultValue);
    }
    int Choice(const wchar_t* key, int defaultValue = 0) const {
        if (!values_ || !values_->getChoice) return defaultValue;
        return values_->getChoice(values_->ctx, key, defaultValue);
    }
    std::wstring String(const wchar_t* key, const std::wstring& defaultValue = L"") const {
        if (!values_ || !values_->getString) return defaultValue;
        wchar_t buf[8192]{};
        int len = values_->getString(values_->ctx, key, buf, static_cast<int>(_countof(buf)));
        if (len < 0) return defaultValue;
        return std::wstring(buf, static_cast<size_t>(len));
    }
    uint32_t Color(const wchar_t* key, uint32_t defaultColor = 0xFFFFFFu) const {
        if (values_ && values_->structSize >= offsetof(EduModConfigValues, getColor) + sizeof(void*) && values_->getColor)
            return values_->getColor(values_->ctx, key, defaultColor);
        return static_cast<uint32_t>(Int(key, static_cast<int>(defaultColor)));
    }
    int Keybind(const wchar_t* key, int defaultVkCode = 0) const {
        if (values_ && values_->structSize >= offsetof(EduModConfigValues, getKeybind) + sizeof(void*) && values_->getKeybind)
            return values_->getKeybind(values_->ctx, key, defaultVkCode);
        return Int(key, defaultVkCode);
    }
    std::wstring RawJson() const {
        if (values_ && values_->structSize >= offsetof(EduModConfigValues, getRawJson) + sizeof(void*) && values_->getRawJson) {
            std::wstring buf(65536, L'\0');
            int len = values_->getRawJson(values_->ctx, buf.data(), static_cast<int>(buf.size()));
            if (len >= 0) {
                buf.resize(static_cast<size_t>(len));
                return buf;
            }
        }
        return L"{}";
    }

private:
    const EduModConfigValues* values_;
};

} // namespace edumod
#endif
