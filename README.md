# 🛡️ L-Chain: Specialized Blockchain Land Registry

Welcome to the **L-Chain Platform**, a state-of-the-art decentralized solution for immutable real estate registration and high-density blockchain auditing. This ecosystem integrates **Geometric Biometric Authentication**, **SHA-256 Document Hashing**, and **Risk-AI Anomaly Detection** to protect the integrity of land ownership records.

---

## 🔐 Platform Access (Default Credentials)

For simulation and audit purposes, the following pre-configured identities are available:

| Role | Email Identity | Security Password | Purpose |
| :--- | :--- | :--- | :--- |
| **👑 Bangalore Admin** | `admin_blr@gov.in` | `admin123` | Bangalore City Registry Approval |
| **🌲 Chikkamagaluru Admin** | `admin_ckm@gov.in`| `admin123` | Chikkamagaluru District Registrar |
| **🏠 Asset Seller** | `seller@lchain.in` | `seller123` | Property Registry & Sale Offers |
| **💸 Market Buyer** | `buyer@lchain.in` | `buyer123` | Discovery & Purchase Portal |

> [!IMPORTANT]
> **Multi-Factor Authentication (2FA)**: After password entry, a 6-digit cryptographic code will be flashed as a **Security Toast** in the top-right corner. All codes are also logged in `CODE_LOG.txt`.

---

## 🚀 Key Innovation Highlights

### 1. 3-Column Command Center Dashboard
*   **System Pulse (Left)**: Real-time network health, block height, and throughput (TPS).
*   **Processing Hub (Middle)**: Central workstation for asset discovery and lifecycle management.
*   **Security Monitor (Right)**: Proactive fraud alerts and biometric identity pulse.

### 2. Biometric Security Suite
*   **Face Recognition**: Extracts unique geometric face signatures (not pixels) for high-speed template matching.
*   **Fingerprint Scanning**: Uses ORB-based minutiae extraction to verify physical identity before sensitive transactions.

### 3. Integrated Audit Console
*   **Public Verification**: Search the global ledger by PID, Survey Number, or Location.
*   **Risk Mitigation**: Automated detection of duplicate survey numbers or abnormal transaction frequency (Mutation rate).
*   **Digital Certificates**: Issuance of cryptographically-signed titles with a verifiable blockchain audit trail.

---

## 🛠️ Developer & Simulation Notes
- **Database**: Ported to `instance/lchain_v2.db`.
- **Encryption**: Uses SHA-256 for document integrity and Bcrypt-simulated hashing for biometric templates.
- **Biometric Simulation**: Uses standard webcam for geometric mesh extraction via OpenCV.

---
*L-Chain: Securing the future of real estate, one block at a time.*
