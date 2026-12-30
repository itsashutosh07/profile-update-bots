// Writes dashboard/login.json: the GitHub token, encrypted with the dashboard username and password.
// Run by .github/workflows/deploy-dashboard.yml with the DASHBOARD_* secrets.
//
// When the GitHub token expires, signing in on the dashboard stops working (the bot itself is not affected).
// Look for "[TOKEN EXPIRED]" in this step's log or in the browser console. To fix it:
//   1. Create a new token: https://github.com/settings/personal-access-tokens/new
//      (this repository only, Actions: Read and write)
//   2. Put it in the DASHBOARD_TOKEN secret: Settings > Secrets and variables > Actions
//   3. Run the "Deploy Dashboard to GitHub Pages" workflow again
const fs = require('fs');
const path = require('path');
const vm = require('vm');

globalThis.crypto ??= require('crypto').webcrypto; // not a global before Node 20

const MIN_PASSWORD_LENGTH = 14;
const WARN_DAYS = 14;
const HOW_TO_FIX = 'To fix it: create a new token (this repository only, Actions: Read and write) at '
    + 'https://github.com/settings/personal-access-tokens/new, update the DASHBOARD_TOKEN secret, '
    + 'then run "Deploy Dashboard to GitHub Pages" again.';
const dashboard = path.join(__dirname, '..', 'dashboard');
const { DASHBOARD_USERNAME, DASHBOARD_PASSWORD, DASHBOARD_TOKEN } = process.env;

// Only reports: an expired token must not stop the dashboard itself from being published
async function reportTokenExpiry(token) {
    let response;
    try {
        response = await fetch('https://api.github.com/user', { headers: { Authorization: `Bearer ${token}` } });
    } catch (error) {
        console.log(`::warning::Could not check the dashboard token: ${error.message}`);
        return;
    }
    if (response.status === 401) {
        console.log(`::error title=Dashboard token expired::[TOKEN EXPIRED] DASHBOARD_TOKEN has expired or was deleted, so dashboard sign-in will not work. ${HOW_TO_FIX}`);
        return;
    }
    if (!response.ok) {
        console.log(`::warning::Could not check the dashboard token: GitHub answered HTTP ${response.status}`);
        return;
    }
    // For example "2027-02-28 18:30:00 UTC"; missing if the token never expires
    const expires = response.headers.get('github-authentication-token-expiration');
    if (!expires) {
        console.log('The dashboard token works. GitHub gave no expiry date for it.');
        await reportTokenAccess(token);
        return;
    }
    const days = Math.floor((new Date(expires.replace(' UTC', 'Z').replace(' ', 'T')) - Date.now()) / 86400000);
    console.log(`The dashboard token works until ${expires} (${days} days left).`);
    await reportTokenAccess(token);
    if (days < WARN_DAYS) {
        console.log(`::warning title=Dashboard token expires soon::DASHBOARD_TOKEN expires in ${days} days. ${HOW_TO_FIX}`);
    }
}

// Asks for a run on a branch that does not exist: GitHub checks the permission first, and nothing can start
async function reportTokenAccess(token) {
    const url = `https://api.github.com/repos/${process.env.GITHUB_REPOSITORY}/actions/workflows/toggle-naukri-bot.yml/dispatches`;
    const response = await fetch(url, {
        method: 'POST',
        headers: { Authorization: `Bearer ${token}` },
        body: JSON.stringify({ ref: 'no-such-branch', inputs: { scheduled_updates_enabled: 'false' } }),
    });
    if (response.status === 422) {
        console.log('The dashboard token is allowed to use the switch.');
    } else {
        console.log(`::error title=Dashboard token cannot use the switch::GitHub answered HTTP ${response.status}. `
            + 'DASHBOARD_TOKEN needs access to this repository with Actions: Read and write.');
    }
}

function findProblem() {
    for (const name of ['DASHBOARD_USERNAME', 'DASHBOARD_PASSWORD', 'DASHBOARD_TOKEN']) {
        if (!process.env[name]?.trim()) {
            return `the ${name} secret is missing`;
        }
    }
    // The encrypted token is public, so a short password could be guessed offline
    if (DASHBOARD_PASSWORD.trim().length < MIN_PASSWORD_LENGTH) {
        return `the DASHBOARD_PASSWORD secret needs at least ${MIN_PASSWORD_LENGTH} characters`;
    }
    return null;
}

async function main() {
    const loginFile = path.join(dashboard, 'login.json');
    const problem = findProblem();
    if (problem) {
        // The page shows this instead of "Wrong username or password"
        fs.writeFileSync(loginFile, JSON.stringify({ problem }));
        console.log(`::error title=Dashboard sign-in is off::Sign-in is off because ${problem}. Fix it, then run this workflow again.`);
        return;
    }
    for (const file of ['ml-kem.js', 'login-crypto.js']) {
        vm.runInThisContext(fs.readFileSync(path.join(dashboard, file), 'utf8'));
    }
    const login = await lockToken(DASHBOARD_TOKEN.trim(), DASHBOARD_USERNAME, DASHBOARD_PASSWORD);
    fs.writeFileSync(loginFile, JSON.stringify(login));
    if (await unlockToken(login, DASHBOARD_USERNAME, DASHBOARD_PASSWORD) !== DASHBOARD_TOKEN.trim()) {
        throw new Error('The sign-in file could not be opened again with the same username and password.');
    }
    console.log('Created the encrypted sign-in file, and it opens with the username and password from the secrets.');
    for (const [name, value] of Object.entries({ DASHBOARD_USERNAME, DASHBOARD_PASSWORD })) {
        if (value !== value.trim()) {
            console.log(`${name} has spaces or a line break around it. They are ignored.`);
        }
    }
    await reportTokenExpiry(DASHBOARD_TOKEN.trim());
}

main().catch((error) => {
    console.log(`::error::${error.message}`);
    process.exit(1);
});
