package com.hexane.synapse;

import android.content.Context;
import android.view.KeyEvent;
import android.view.inputmethod.*;
import android.widget.EditText;
import android.text.InputType;

public final class NeuralKeyboard extends EditText {

    private NeuralRdp rdp;

    public NeuralKeyboard(Context context) {
        super(context);

        setSingleLine(true);
        setSaveEnabled(false);

        setInputType(
            InputType.TYPE_CLASS_TEXT |
            InputType.TYPE_TEXT_VARIATION_VISIBLE_PASSWORD |
            InputType.TYPE_TEXT_FLAG_NO_SUGGESTIONS
        );

        setImeOptions(
            EditorInfo.IME_ACTION_NONE |
            EditorInfo.IME_FLAG_NO_PERSONALIZED_LEARNING |
            EditorInfo.IME_FLAG_NO_EXTRACT_UI
        );
    }

    public void setRdp(NeuralRdp rdp) {
        this.rdp = rdp;
    }

    private void backspace(int count) {
        if (rdp == null) return;

        for (int i = 0; i < count; i++)
            rdp.key(0x08);
    }

    @Override
    public InputConnection onCreateInputConnection(EditorInfo out) {

        InputConnection base =
            super.onCreateInputConnection(out);

        if (base == null) return null;

        return new InputConnectionWrapper(base, true) {

            private String composing = "";

            private void send(CharSequence text) {
                if (rdp != null && rdp.isConnected())
                    rdp.typeText(text.toString());
            }

            @Override
            public boolean commitText(
                CharSequence text, int position) {

                composing = "";
                send(text);
                return true;
            }

            @Override
            public boolean setComposingText(
                CharSequence text, int position) {

                composing = text.toString();
                return true;
            }

            @Override
            public boolean finishComposingText() {
                if (!composing.isEmpty()) {
                    send(composing);
                    composing = "";
                }
                return true;
            }

            @Override
            public boolean deleteSurroundingText(
                int before, int after) {

                if (!composing.isEmpty()) {
                    int end = Math.max(
                        0, composing.length() - before);
                    composing = composing.substring(0, end);
                    return true;
                }

                backspace(before);

                if (rdp != null) {
                    for (int i=0; i<after; i++)
                        rdp.key(0x12E);
                }

                return true;
            }

            @Override
            public boolean deleteSurroundingTextInCodePoints(
                int before, int after) {

                return deleteSurroundingText(before, after);
            }

            @Override
            public boolean sendKeyEvent(KeyEvent event) {

                if (event.getKeyCode() == KeyEvent.KEYCODE_DEL) {
                    if (event.getAction() == KeyEvent.ACTION_DOWN)
                        deleteSurroundingText(1, 0);
                    return true;
                }

                if (event.getKeyCode() == KeyEvent.KEYCODE_ENTER) {
                    if (event.getAction() == KeyEvent.ACTION_DOWN
                        && rdp != null) {
                        finishComposingText();
                        rdp.key(0x0D);
                    }
                    return true;
                }

                if (event.getAction() == KeyEvent.ACTION_DOWN) {
                    int c = event.getUnicodeChar();

                    if (c > 0 && Character.isValidCodePoint(c)) {
                        send(new String(Character.toChars(c)));
                        return true;
                    }
                }

                return super.sendKeyEvent(event);
            }

            @Override
            public boolean performEditorAction(int action) {
                finishComposingText();
                if (rdp != null) rdp.key(0x0D);
                return true;
            }
        };
    }
}

