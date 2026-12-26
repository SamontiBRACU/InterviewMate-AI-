/** The browser's own voices: free, offline on most systems, and no text leaves the app. */
export const canSpeak = () => typeof window !== "undefined" && "speechSynthesis" in window;

export function speak(text: string, language: "en" | "bn", rate = 1): boolean {
  if (!canSpeak()) return false;
  const voices = speechSynthesis.getVoices();
  const voice = voices.find((v) => v.lang.toLowerCase().startsWith(language));
  if (language === "bn" && voices.length > 0 && !voice) return false;
  const utterance = new SpeechSynthesisUtterance(text);
  utterance.lang = language === "bn" ? "bn-BD" : "en-US";
  if (voice) utterance.voice = voice;
  utterance.rate = rate;
  speechSynthesis.cancel();
  speechSynthesis.speak(utterance);
  return true;
}
