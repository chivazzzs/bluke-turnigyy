package dev.arnv.bluke.bluetooth

import android.net.LocalServerSocket
import android.net.LocalSocket
import android.net.LocalSocketAddress
import java.io.DataOutputStream
import kotlin.concurrent.thread

/**
 * Streams gamepad state to a PC helper over `adb forward` (USB).
 * Uses a local socket, so no INTERNET permission is needed.
 */
object UsbBridge {
    private const val NAME = "bluke_gamepad"

    private class State(
        val buttons: Int, val dpad: Int,
        val lx: Float, val ly: Float, val rx: Float, val ry: Float, val rest: Float,
    )

    @Volatile private var state = State(0, 0, 0f, 0f, 0f, 0f, 0f)
    @Volatile var connected = false
        private set
    @Volatile private var server: LocalServerSocket? = null
    val enabled get() = server != null

    fun publish(buttons: Int, dpad: Int, lx: Float, ly: Float, rx: Float, ry: Float, rest: Float) {
        state = State(buttons, dpad, lx, ly, rx, ry, rest)
    }

    @Synchronized
    fun setEnabled(on: Boolean) {
        if (on == enabled) return
        if (!on) {
            server = null
            // close() alone does not unblock accept(), so wake it with a dummy connection
            runCatching { LocalSocket().use { it.connect(LocalSocketAddress(NAME)) } }
            return
        }
        val s = runCatching { LocalServerSocket(NAME) }.getOrNull() ?: return
        server = s
        thread(isDaemon = true, name = "usb-bridge") {
            while (server === s) {
                runCatching {
                    s.accept().use { client ->
                        // Only adb (shell or root) may read the controller
                        val uid = client.peerCredentials.uid
                        if (server === s && (uid == 2000 || uid == 0)) stream(s, client)
                    }
                }
                connected = false
            }
            runCatching { s.close() }
        }
    }

    private fun stream(s: LocalServerSocket, client: LocalSocket) {
        val out = DataOutputStream(client.outputStream.buffered())
        connected = true
        while (server === s) {
            val v = state
            out.writeByte(0xB1)
            out.writeInt(v.buttons)
            out.writeByte(v.dpad)
            for (f in floatArrayOf(v.lx, v.ly, v.rx, v.ry, v.rest)) out.writeFloat(f)
            out.flush()
            Thread.sleep(8)
        }
    }
}
