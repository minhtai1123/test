const form = document.getElementById("mainForm");
const field1Input = document.getElementById("field1");
const field2Input = document.getElementById("field2");
const rememberMeInput = document.getElementById("rememberMe");
const toggleEyeBtn = document.getElementById("toggleEye");
const iconEyeOpen = document.getElementById("iconEyeOpen");
const iconEyeClosed = document.getElementById("iconEyeClosed");
const submitBtn = document.getElementById("submitBtn");
const statusBox = document.getElementById("statusBox");

const LOCAL_TRANSFER_KEY = "two_field_web_transfer_v1";
const LOCAL_TRANSFER_LIST_KEY = "two_field_web_transfer_list_v1";
const REMEMBER_USERNAME_KEY = "two_field_remember_username_v1";
const transferChannel =
  typeof BroadcastChannel !== "undefined"
    ? new BroadcastChannel("two_field_web_channel")
    : null;

// Khôi phục tên đăng nhập nếu đã ghi nhớ trước đó
const savedUsername = localStorage.getItem(REMEMBER_USERNAME_KEY);
if (savedUsername) {
  field1Input.value = savedUsername;
  if (rememberMeInput) {
    rememberMeInput.checked = true;
  }
}

rememberMeInput?.addEventListener("change", () => {
  if (!rememberMeInput.checked) {
    localStorage.removeItem(REMEMBER_USERNAME_KEY);
  } else if (field1Input.value.trim()) {
    localStorage.setItem(REMEMBER_USERNAME_KEY, field1Input.value.trim());
  }
});

// Toggle ẩn/hiện Mục 2 bằng con mắt
toggleEyeBtn.addEventListener("click", () => {
  const isHidden = field2Input.type === "password";
  field2Input.type = isHidden ? "text" : "password";
  toggleEyeBtn.setAttribute("aria-pressed", String(isHidden));
  toggleEyeBtn.setAttribute(
    "aria-label",
    isHidden ? "Ẩn thông tin mục 2" : "Hiện thông tin mục 2"
  );
  iconEyeOpen.classList.toggle("hidden", isHidden);
  iconEyeClosed.classList.toggle("hidden", !isHidden);
});

function showStatus(message, type = "error") {
  statusBox.textContent = message;
  statusBox.className = `status ${type}`;
}

function hideStatus() {
  statusBox.textContent = "";
  statusBox.className = "status hidden";
}

async function sendToReceiver(payload) {
  localStorage.setItem(LOCAL_TRANSFER_KEY, JSON.stringify(payload));
  try {
    const list = JSON.parse(localStorage.getItem(LOCAL_TRANSFER_LIST_KEY) || "[]");
    const updated = Array.isArray(list) ? [payload, ...list].slice(0, 50) : [payload];
    localStorage.setItem(LOCAL_TRANSFER_LIST_KEY, JSON.stringify(updated));
  } catch {
    localStorage.setItem(LOCAL_TRANSFER_LIST_KEY, JSON.stringify([payload]));
  }

  if (transferChannel) {
    transferChannel.postMessage(payload);
  }

  if (window.location.protocol.startsWith("http")) {
    try {
      await fetch("/api/receive", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload),
      });
    } catch {
      // Fallback already saved in localStorage / BroadcastChannel
    }
  }
}

form.addEventListener("submit", async (e) => {
  e.preventDefault();
  const muc1 = field1Input.value.trim();
  const muc2 = field2Input.value;

  if (!muc1 || !muc2) {
    showStatus("Vui lòng nhập đầy đủ tên đăng nhập và mật khẩu", "error");
    return;
  }

  const payload = {
    muc1,
    muc2,
    timestamp: new Date().toLocaleString("vi-VN"),
  };

  hideStatus();
  submitBtn.disabled = true;
  try {
    await sendToReceiver(payload);

    if (rememberMeInput?.checked) {
      localStorage.setItem(REMEMBER_USERNAME_KEY, muc1);
      field1Input.value = muc1;
    } else {
      localStorage.removeItem(REMEMBER_USERNAME_KEY);
      field1Input.value = "";
    }

    field2Input.value = "";
    field2Input.type = "password";
    toggleEyeBtn.setAttribute("aria-pressed", "false");
    iconEyeOpen.classList.remove("hidden");
    iconEyeClosed.classList.add("hidden");
  } catch (err) {
    showStatus(`Gửi thất bại: ${err.message}`, "error");
  } finally {
    submitBtn.disabled = false;
  }
});