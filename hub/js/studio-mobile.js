(function () {
  function isMobile() {
    return window.matchMedia("(max-width: 640px)").matches;
  }

  function initActionBar({
    quickCreateBtn,
    quickStatus,
    customCreateBtn,
    customStatus,
    modeQuick,
    modeCustom,
    customPanel,
  }) {
    const bar = document.getElementById("studio-action-bar");
    const actionStatus = document.getElementById("studio-action-status");
    const actionPrimary = document.getElementById("studio-action-primary");
    if (!bar || !actionStatus || !actionPrimary) return;

    let resultSheetVisible = false;

    function isQuickMode() {
      if (customPanel) return customPanel.hidden;
      return modeQuick?.classList.contains("active") ?? true;
    }

    function activeStatusEl() {
      return isQuickMode() ? quickStatus : customStatus;
    }

    function syncStatus() {
      const source = activeStatusEl();
      actionStatus.textContent = source?.textContent || "";
    }

    function setBarVisible(visible) {
      bar.hidden = !visible;
      document.body.classList.toggle("studio-action-bar-visible", visible && isMobile());
    }

    function updateBar() {
      if (!isMobile() || resultSheetVisible) {
        setBarVisible(false);
        return;
      }

      if (isQuickMode()) {
        setBarVisible(true);
        actionPrimary.textContent = "Create";
        syncStatus();
        return;
      }

      if (customPanel && !customPanel.hidden) {
        setBarVisible(true);
        actionPrimary.textContent = "Create";
        syncStatus();
        return;
      }

      setBarVisible(false);
    }

    actionPrimary.addEventListener("click", () => {
      if (isQuickMode()) {
        quickCreateBtn?.click();
      } else {
        customCreateBtn?.click();
      }
    });

    modeQuick?.addEventListener("click", updateBar);
    modeCustom?.addEventListener("click", updateBar);

    window.addEventListener("resize", updateBar);

    const statusObserver = new MutationObserver(syncStatus);
    [quickStatus, customStatus].forEach((el) => {
      if (el) {
        statusObserver.observe(el, { childList: true, characterData: true, subtree: true });
      }
    });

    document.addEventListener("maliburoad:result-sheet-open", () => {
      resultSheetVisible = true;
      setBarVisible(false);
    });

    document.addEventListener("maliburoad:result-sheet-close", () => {
      resultSheetVisible = false;
      updateBar();
    });

    updateBar();
  }

  window.MalibuStudioMobile = {
    init: initActionBar,
    isMobile,
  };
})();