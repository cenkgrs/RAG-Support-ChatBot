<script setup>

import '../assets/main.css'

import { ref, onMounted } from "vue";
import axios from "axios";
import { API_URL } from "@/config";
import { renderMessage } from "@/utils/renderMessage";

const bgColor = ref("#fa4238");
const header = ref("Evia Home");
const logo = ref("https://www.eviahome.com.tr/storage/evia300-1.png");

const userInput = ref("");
const messages = ref([]);

const isTyping = ref(false);

const userKey = crypto.randomUUID();

onMounted(() => {
	// URL'i tam al
	const fullUrl = window.location.href;
	const queryString = fullUrl.split("?")[1] || "";
	const params = new URLSearchParams(queryString);

	bgColor.value = params.get("bg") || "#fa4238";
	header.value = params.get("header") || "Evia Home";
	logo.value = "/argedestek-transparent.png";

	document.addEventListener("change", async (e) => {
		if (e.target && e.target.id === "chatUpload") {
			handleImageUploadFromChat(e.target.files[0]);
		}
	});

});

// Geçmiş ham Markdown olarak tutulur, HTML'e yalnızca gösterirken çevrilir
const askBot = async (content) => {
	messages.value.push({ role: "user", content });
	isTyping.value = true;
	scrollToMessage();

	try {
		const res = await axios.post(`${API_URL}/chat`, {
			userKey: userKey,
			messages: messages.value
				.filter((m) => !m.failed)
				.slice(-20)
				.map(({ role, content }) => ({ role, content })),
		});
		messages.value.push({ role: "assistant", content: res.data.reply });
	} catch (err) {
		messages.value.push({
			role: "assistant",
			content: "Şu anda yanıt veremiyorum. Lütfen biraz sonra tekrar deneyin.",
			failed: true,
		});
	}

	isTyping.value = false;
	scrollToMessage();
};

const sendMessage = () => {
	const content = userInput.value.trim();
	if (!content || isTyping.value) return;
	userInput.value = "";
	return askBot(content);
};

const scrollToMessage = () => {
	setTimeout(function () {
		const lastMessage = document.getElementsByClassName('message')[document.getElementsByClassName('message').length - 1];

		if (typeof lastMessage !== 'undefined') {
			lastMessage.scrollIntoView({ behavior: 'smooth' })
		}
	}, 100);
}

const closeWidget = () => {
	window.parent.postMessage({ type: 'CLOSE_CHAT_WIDGET' }, '*');
};

const handleImageUploadFromChat = async (file) => {
	if (!file) return;

	try {
		const res = await axios.post(`${API_URL}/upload-image`, {
			userKey: userKey,
			image: await toBase64(file),
		});
		await askBot(res.data.url);
	} catch (err) {
		messages.value.push({
			role: "assistant",
			content: "Resim yüklenemedi. Lütfen 5 MB'tan küçük bir PNG, JPG veya WEBP deneyin.",
			failed: true,
		});
		scrollToMessage();
	}
};

function toBase64(file) {
    return new Promise((resolve, reject) => {
        const reader = new FileReader();
        reader.readAsDataURL(file);
        reader.onload = () => resolve(reader.result);
        reader.onerror = error => reject(error);
    });
}


</script>



<template>
	<div class="chat-box">
		<div class="chat-header" :style="{ backgroundColor: bgColor }">
			<!--<img :src="logo" alt="">-->
			<h3>{{ header }}</h3>
			<button class="close-btn" id="close-button" @click="closeWidget">×</button>
		</div>

		<div class="messages">
			<div v-for="(msg, index) in messages" :key="index" :class="['message', msg.role]">
				<div v-if="msg.role === 'user'" class="bubble"
					:style="{ backgroundColor: bgColor, boxShadow: '0 0 1px 1px ' + bgColor }">{{ msg.content }}</div>
				<div v-else class="bubble" v-html="renderMessage(msg.content)"></div>
			</div>

			<div v-if="isTyping" class="assistant message fade-in">
				<div class="bubble">
					<div class="typing-dots">
						<span :style="{ backgroundColor: bgColor }"></span><span
							:style="{ backgroundColor: bgColor }"></span><span
							:style="{ backgroundColor: bgColor }"></span>
					</div>
				</div>

			</div>
		</div>

		<div class="composer-inner">
			<input v-model="userInput" @keyup.enter="sendMessage" maxlength="2000" placeholder="Mesajınızı yazın..." />
			<button class="send" :style="{ backgroundColor: bgColor }" :disabled="isTyping" @click="sendMessage">Gönder</button>
		</div>
	</div>
</template>
