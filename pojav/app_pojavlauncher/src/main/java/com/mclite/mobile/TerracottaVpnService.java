package com.mclite.mobile;

import android.content.Intent;
import android.net.VpnService;
import android.os.ParcelFileDescriptor;

import net.burningtnt.terracotta.TerracottaAndroidAPI;

/**
 * 陶瓦联机需要的 VpnService：把系统 TUN 设备交给 Terracotta 原生层。
 * 只在用户授权并触发房间/加入时启动。
 */
public final class TerracottaVpnService extends VpnService {

    private static ParcelFileDescriptor tun;

    @Override
    public int onStartCommand(Intent intent, int flags, int startId) {
        TerracottaAndroidAPI.VpnServiceRequest request =
                TerracottaAndroidAPI.getPendingVpnServiceRequest();
        if (request == null) {
            stopSelf();
            return START_NOT_STICKY;
        }
        Builder builder = new Builder()
                .setSession("MCLite 陶瓦联机")
                .setMtu(1400);
        try {
            ParcelFileDescriptor fd = request.startVpnService(builder);
            if (fd == null) {
                request.reject();
                stopSelf();
                return START_NOT_STICKY;
            }
            if (tun != null) {
                try { tun.close(); } catch (Exception ignored) { }
            }
            tun = fd;
            return START_STICKY;
        } catch (Throwable e) {
            try { request.reject(); } catch (Throwable ignored) { }
            stopSelf();
            return START_NOT_STICKY;
        }
    }

    @Override
    public void onDestroy() {
        if (tun != null) {
            try { tun.close(); } catch (Exception ignored) { }
            tun = null;
        }
        super.onDestroy();
    }
}
