const messagesEl = document.getElementById("messages");
const formEl = document.getElementById("chat-form");
const inputEl = document.getElementById("prompt-input");
const sendBtnEl = document.getElementById("send-btn");
const newChatBtnEl = document.getElementById("new-chat-btn");
const providerSelectEl = document.getElementById("provider-select");
const modelLabelEl = document.getElementById("model-label");

const PROVIDER_MODELS = {
  deepseek: "deepseek-chat",
  yandex: "yandexgpt",
};

const history = [
  {
    role: "system",
    content:
      "You are a helpful AI assistant. Keep answers concise, practical, and in English unless asked otherwise.",
  },
];

addMessage(
  "assistant",
  "Привет! Я готов помочь. YandexGPT выбран как базовый провайдер."
);

function addMessage(role, content) {
  const div = document.createElement("div");
  div.className = `message ${role}`;
  div.textContent = content;
  messagesEl.appendChild(div);
  messagesEl.scrollTop = messagesEl.scrollHeight;
}

function setBusy(isBusy) {
  sendBtnEl.disabled = isBusy;
  inputEl.disabled = isBusy;
  sendBtnEl.classList.toggle("sending", isBusy);
}

function autoresizeTextarea() {
  inputEl.style.height = "auto";
  inputEl.style.height = `${Math.min(inputEl.scrollHeight, 220)}px`;
}

function formatApiError(errorValue) {
  if (!errorValue) {
    return "Ошибка вызова API";
  }
  if (typeof errorValue === "string") {
    return errorValue;
  }
  if (typeof errorValue === "object") {
    if (typeof errorValue.message === "string") {
      return errorValue.message;
    }
    try {
      return JSON.stringify(errorValue);
    } catch {
      return "Ошибка вызова API";
    }
  }
  return String(errorValue);
}

async function requestCompletion() {
  const provider = providerSelectEl.value;
  const response = await fetch("/api/chat", {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
    },
    body: JSON.stringify({ provider, messages: history }),
  });

  let payload = {};
  try {
    payload = await response.json();
  } catch {
    payload = {};
  }

  if (!response.ok) {
    throw new Error(formatApiError(payload.error));
  }

  return payload.reply;
}

function showTypingIndicator() {
  const div = document.createElement("div");
  div.className = "message assistant";
  div.id = "typing-indicator";
  div.innerHTML =
    '<div class="typing-indicator"><span></span><span></span><span></span></div>';
  messagesEl.appendChild(div);
  messagesEl.scrollTop = messagesEl.scrollHeight;
}

function hideTypingIndicator() {
  const typing = document.getElementById("typing-indicator");
  if (typing) {
    typing.remove();
  }
}

formEl.addEventListener("submit", async (event) => {
  event.preventDefault();

  const text = inputEl.value.trim();
  if (!text) {
    return;
  }

  addMessage("user", text);
  history.push({ role: "user", content: text });
  inputEl.value = "";
  autoresizeTextarea();
  setBusy(true);
  showTypingIndicator();

  try {
    const reply = await requestCompletion();
    hideTypingIndicator();
    history.push({ role: "assistant", content: reply });
    addMessage("assistant", reply);
  } catch (error) {
    hideTypingIndicator();
    addMessage("system", `Грешка: ${error.message}`);
  } finally {
    setBusy(false);
    inputEl.focus();
  }
});

inputEl.addEventListener("input", autoresizeTextarea);
autoresizeTextarea();
modelLabelEl.textContent = PROVIDER_MODELS[providerSelectEl.value] || "unknown-model";

providerSelectEl.addEventListener("change", () => {
  modelLabelEl.textContent = PROVIDER_MODELS[providerSelectEl.value] || "unknown-model";
  addMessage(
    "system",
    `Провайдер переключен: ${providerSelectEl.value === "yandex" ? "YandexGPT" : "DeepSeek"}`
  );
});

newChatBtnEl.addEventListener("click", () => {
  history.splice(1);
  messagesEl.innerHTML = "";
  addMessage("assistant", "Новый чат начат. Чем могу помочь?");
});
