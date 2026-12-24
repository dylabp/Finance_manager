/* LifeLedger Desktop Device Key Store (Zero-Knowledge Local Persistence)
 *
 * Stores ONLY opaque, NON-EXTRACTABLE Web Crypto CryptoKey handles (extractable: false)
 * inside IndexedDB so users can opt in to "Stay signed in / Remember on this computer"
 * for E2EE Sync and Lockdown Ledger without EVER saving raw passphrases or key bytes.
 */
(function (root) {
  "use strict";

  const DB_NAME = "lifeledger_desktop_keys_v1";
  const STORE = "keys";
  let _dbPromise = null;

  function openDb() {
    if (_dbPromise) return _dbPromise;
    _dbPromise = new Promise((resolve, reject) => {
      if (!root.indexedDB) {
        reject(new Error("IndexedDB is unavailable in this browser."));
        return;
      }
      const req = root.indexedDB.open(DB_NAME, 1);
      req.onupgradeneeded = () => {
        const db = req.result;
        if (!db.objectStoreNames.contains(STORE)) db.createObjectStore(STORE);
      };
      req.onsuccess = () => resolve(req.result);
      req.onerror = () => reject(req.error || new Error("Could not open key store."));
    });
    return _dbPromise;
  }

  async function kvGet(key) {
    try {
      const db = await openDb();
      return await new Promise((resolve, reject) => {
        const tx = db.transaction(STORE, "readonly");
        const r = tx.objectStore(STORE).get(key);
        r.onsuccess = () => resolve(r.result === undefined ? null : r.result);
        r.onerror = () => reject(r.error);
      });
    } catch {
      return null;
    }
  }

  async function kvSet(key, val) {
    try {
      const db = await openDb();
      return await new Promise((resolve, reject) => {
        const tx = db.transaction(STORE, "readwrite");
        tx.objectStore(STORE).put(val, key);
        tx.oncomplete = () => resolve(true);
        tx.onerror = () => reject(tx.error);
      });
    } catch {
      return false;
    }
  }

  async function kvDel(key) {
    try {
      const db = await openDb();
      return await new Promise((resolve, reject) => {
        const tx = db.transaction(STORE, "readwrite");
        tx.objectStore(STORE).delete(key);
        tx.oncomplete = () => resolve(true);
        tx.onerror = () => reject(tx.error);
      });
    } catch {
      return false;
    }
  }

  root.LifeLedgerDeviceKeys = {
    getSyncKey: () => kvGet("sync_device_key"),
    setSyncKey: (handle) => kvSet("sync_device_key", {
      dek: handle.dek, // Non-extractable CryptoKey
      key_epoch: Number(handle.key_epoch || 1),
      user_id: Number(handle.user_id),
      saved_at: new Date().toISOString(),
    }),
    clearSyncKey: () => kvDel("sync_device_key"),

    getLockdownKey: () => kvGet("lockdown_key"),
    setLockdownKey: (cryptoKey, kdfSalt, lockedAt) => kvSet("lockdown_key", {
      key: cryptoKey, // Non-extractable CryptoKey
      kdf_salt: String(kdfSalt || ""),
      locked_at: String(lockedAt || ""),
      saved_at: new Date().toISOString(),
    }),
    clearLockdownKey: () => kvDel("lockdown_key"),

    getVaultKey: () => kvGet("vault_key"),
    setVaultKey: (cryptoKey, kdfSalt, secretKind) => kvSet("vault_key", {
      key: cryptoKey, // Non-extractable CryptoKey
      kdf_salt: String(kdfSalt || ""),
      secret_kind: String(secretKind || "passphrase"),
      saved_at: new Date().toISOString(),
    }),
    clearVaultKey: () => kvDel("vault_key"),

    getMailKeys: async () => (await kvGet("mail_keys")) || {},
    setMailKey: async (saltB64, cryptoKey, iters) => {
      if (!saltB64 || !cryptoKey) return false;
      const cur = (await kvGet("mail_keys")) || {};
      cur[String(saltB64)] = { key: cryptoKey, iters: Number(iters || 310000), saved_at: new Date().toISOString() };
      return kvSet("mail_keys", cur);
    },
    clearMailKeys: () => kvDel("mail_keys"),

    clearAll: async () => {
      await kvDel("sync_device_key");
      await kvDel("lockdown_key");
      await kvDel("vault_key");
      await kvDel("mail_keys");
      return true;
    },
  };
})(typeof window !== "undefined" ? window : globalThis);
