package com.hexane.synapse;

import android.content.Context;
import android.content.SharedPreferences;
import android.security.keystore.KeyGenParameterSpec;
import android.security.keystore.KeyProperties;
import android.util.Base64;

import java.security.KeyStore;
import javax.crypto.Cipher;
import javax.crypto.KeyGenerator;
import javax.crypto.SecretKey;
import javax.crypto.spec.GCMParameterSpec;
import java.nio.charset.StandardCharsets;

import org.json.JSONObject;

public final class NeuralCredentials {

    private final String ALIAS;

    private final SharedPreferences prefs;

    public NeuralCredentials(Context context,String scope) {
        if(!scope.matches("[a-f0-9]{128}"))throw new IllegalArgumentException("Invalid device identity");
        ALIAS="synapse_v2_"+scope;
        prefs = context.getSharedPreferences(
            "neural_v2_"+scope, Context.MODE_PRIVATE);
    }

    private SecretKey key(boolean create) throws Exception {
        KeyStore store = KeyStore.getInstance("AndroidKeyStore");
        store.load(null);

        if (store.containsAlias(ALIAS))
            return (SecretKey) store.getKey(ALIAS, null);

        if (!create)
            throw new IllegalStateException("Missing key");

        KeyGenerator generator = KeyGenerator.getInstance(
            KeyProperties.KEY_ALGORITHM_AES, "AndroidKeyStore");

        generator.init(new KeyGenParameterSpec.Builder(
            ALIAS,
            KeyProperties.PURPOSE_ENCRYPT |
            KeyProperties.PURPOSE_DECRYPT)
            .setBlockModes(KeyProperties.BLOCK_MODE_GCM)
            .setEncryptionPaddings(
                KeyProperties.ENCRYPTION_PADDING_NONE)
            .setKeySize(256)
            .build());

        return generator.generateKey();
    }

    public void save(String user, String pass,
                     boolean auto) throws Exception {

        JSONObject data = new JSONObject()
            .put("username", user)
            .put("password", pass)
            .put("auto", auto);

        Cipher cipher = Cipher.getInstance("AES/GCM/NoPadding");
        cipher.init(Cipher.ENCRYPT_MODE, key(true));

        byte[] encrypted = cipher.doFinal(
            data.toString().getBytes(StandardCharsets.UTF_8));

        if (!prefs.edit()
            .putString("data", Base64.encodeToString(
                encrypted, Base64.NO_WRAP))
            .putString("iv", Base64.encodeToString(
                cipher.getIV(), Base64.NO_WRAP))
            .commit())
            throw new IllegalStateException("Save failed");
    }

    public JSONObject load() throws Exception {
        String data = prefs.getString("data", null);
        String iv = prefs.getString("iv", null);

        if (data == null || iv == null)
            return null;

        Cipher cipher = Cipher.getInstance("AES/GCM/NoPadding");

        cipher.init(Cipher.DECRYPT_MODE, key(false),
            new GCMParameterSpec(128,
                Base64.decode(iv, Base64.NO_WRAP)));

        return new JSONObject(new String(
            cipher.doFinal(Base64.decode(data, Base64.NO_WRAP)),
            StandardCharsets.UTF_8));
    }

    public void forget() throws Exception {
        KeyStore store = KeyStore.getInstance("AndroidKeyStore");
        store.load(null);
        store.deleteEntry(ALIAS);

        if (!prefs.edit().clear().commit())
            throw new IllegalStateException("Clear failed");
    }
}

