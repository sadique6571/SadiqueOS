# SadiqueOS login

Open SadiqueOS-Login.html offline for an interaction preview. The visible password is fixed sample text. The preview has no credential input, login backend, network access or power actions. Test with a single click, Space or Enter, then Back or Escape. The clock uses Asia/Karachi.

pc-screenlock.patch targets the PC product of [applications_screenlock](https://github.com/eclipse-oniro-mirrors/applications_screenlock/tree/OpenHarmony-7.0-Release) on OpenHarmony 7.0. It changes the slide page to a focused button, reuses the stock lock service and password components, and styles the three password pages. Apply from that source tree with git apply after checking the revision. The upstream files are Apache-2.0. The patch does not change password checks.

The pinned Oniro image currently supplies its active ScreenLockExtensionService through com.ohos.sceneboard. The separate PC SystemUI source patch is not active in that image. Integration requires a matching source build and a test of real authentication and relocking. Never substitute the HTML preview for system login.
