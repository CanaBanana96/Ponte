import { createContext, useContext } from "react";

/* walk = { name, n }: a request to open a worked example in the engine room; n changes on every request.
   openGlossary(key) opens the glossary page at that entry. openMethods("read/chunking") opens the Methods page at that block;
   backFromMethods() returns to the section it was opened from, at the same scroll position. */
export const AppContext = createContext({ replay: false, health: null, clauseTypes: {}, rowSentences: {}, theme: "light", walk: null, openWalk: () => {}, openGlossary: () => {}, glossaryAt: null, openMethods: () => {}, methodsAt: null, backFromMethods: () => {} });
export const useApp = () => useContext(AppContext);

/* The glossary keys a screen underlines on first view (null = all of them). Inside a "More detail" section every term is underlined. */
export const TermScope = createContext(null);
export const InDetail = createContext(false);
