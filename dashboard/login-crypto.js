// Locks the GitHub token with a username and password, and unlocks it again.
// Used by the dashboard (unlock) and tools/create-login.js (lock). Needs ml-kem.js.
//
// The password gives two secrets: an ML-KEM-1024 key pair (post-quantum) and a classic one.
// The AES-256-GCM key needs both, so it stays safe as long as either holds.
const LOGIN_ITERATIONS = 1000000;

const toBase64 = (bytes) => btoa(String.fromCharCode(...bytes));
const fromBase64 = (text) => Uint8Array.from(atob(text), (c) => c.charCodeAt(0));
const utf8 = (text) => new TextEncoder().encode(text);

async function expandSecret(secret, purpose, length) {
    const key = await crypto.subtle.importKey('raw', secret, 'HKDF', false, ['deriveBits']);
    const params = { name: 'HKDF', hash: 'SHA-512', salt: new Uint8Array(), info: utf8(`naukri-dashboard ${purpose}`) };
    return new Uint8Array(await crypto.subtle.deriveBits(params, key, length * 8));
}

async function passwordSecrets(username, password, salt, iterations) {
    // Spaces and line breaks around either one are ignored: they are easy to paste by accident
    const login = JSON.stringify([username.trim().toLowerCase(), password.trim().normalize('NFKC')]);
    const material = await crypto.subtle.importKey('raw', utf8(login), 'PBKDF2', false, ['deriveBits']);
    const slow = await crypto.subtle.deriveBits({ name: 'PBKDF2', hash: 'SHA-512', salt, iterations }, material, 512);
    return {
        keyPair: postQuantum.ml_kem1024.keygen(await expandSecret(slow, 'ml-kem seed', 64)),
        classic: await expandSecret(slow, 'classic secret', 32),
    };
}

async function tokenKey(classic, sharedSecret) {
    const key = await expandSecret(new Uint8Array([...classic, ...sharedSecret]), 'token key', 32);
    return crypto.subtle.importKey('raw', key, 'AES-GCM', false, ['encrypt', 'decrypt']);
}

async function lockToken(token, username, password) {
    const salt = crypto.getRandomValues(new Uint8Array(16));
    const iv = crypto.getRandomValues(new Uint8Array(12));
    const { keyPair, classic } = await passwordSecrets(username, password, salt, LOGIN_ITERATIONS);
    const { cipherText, sharedSecret } = postQuantum.ml_kem1024.encapsulate(keyPair.publicKey);
    const key = await tokenKey(classic, sharedSecret);
    const data = await crypto.subtle.encrypt({ name: 'AES-GCM', iv }, key, utf8(token));
    return {
        iterations: LOGIN_ITERATIONS,
        salt: toBase64(salt),
        kem: toBase64(cipherText),
        iv: toBase64(iv),
        data: toBase64(new Uint8Array(data)),
    };
}

// Returns null if the username or password is wrong
async function unlockToken(login, username, password) {
    const { keyPair, classic } = await passwordSecrets(username, password, fromBase64(login.salt), login.iterations);
    const sharedSecret = postQuantum.ml_kem1024.decapsulate(fromBase64(login.kem), keyPair.secretKey);
    const key = await tokenKey(classic, sharedSecret);
    try {
        const data = await crypto.subtle.decrypt({ name: 'AES-GCM', iv: fromBase64(login.iv) }, key, fromBase64(login.data));
        return new TextDecoder().decode(data);
    } catch {
        return null;
    }
}
