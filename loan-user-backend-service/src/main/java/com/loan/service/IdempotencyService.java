package com.loan.service;

import com.loan.dto.LoanTransferDTO;
import com.loan.dto.OooStatusRequest;
import com.loan.dto.UserDTO;
import com.loan.entity.WriteReceipt;
import com.loan.exception.LoanConflictException;
import com.loan.repository.WriteReceiptRepository;
import lombok.RequiredArgsConstructor;
import org.springframework.stereotype.Service;
import org.springframework.transaction.support.TransactionTemplate;
import tools.jackson.databind.ObjectMapper;

import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.time.Duration;
import java.time.Instant;
import java.util.HexFormat;
import java.util.List;
import java.util.Locale;
import java.util.TreeSet;
import java.util.function.Supplier;

@Service
@RequiredArgsConstructor
public class IdempotencyService {
    private static final Duration WINDOW = Duration.ofHours(1);
    private final WriteReceiptRepository receipts;
    private final TransactionTemplate transactions;
    private final ObjectMapper json;
    private final UserService users;
    private final LoanService loans;

    public UserDTO updateStatus(String key, String username, OooStatusRequest request) {
        if (key == null) return users.updateOooStatus(username, request);
        return execute(key, List.of("ooo", username.toLowerCase(Locale.ROOT), request.isOooStatus()),
                () -> users.updateOooStatus(username, request));
    }

    public void transfer(String key, LoanTransferDTO request) {
        if (key == null) {
            loans.transferLoans(request);
            return;
        }
        // The manual API treats order and duplicates as immaterial, and [] as all loans.
        var ids = request.getLoanIds() == null ? List.of() : new TreeSet<>(request.getLoanIds());
        execute(key, List.of("transfer", request.getFromUsername().toLowerCase(Locale.ROOT),
                request.getToUsername().toLowerCase(Locale.ROOT), request.isRequireSourceOoo(), ids), () -> {
            loans.transferLoans(request);
            return null; // The transfer endpoint returns an empty 200 response.
        });
    }

    // One local H2 instance per JVM. Hold the lock through transaction commit so
    // a concurrent duplicate observes either the committed receipt or a rollback.
    private synchronized UserDTO execute(String key, List<?> arguments, Supplier<UserDTO> action) {
        if (key.isBlank() || key.length() > 128) {
            throw new LoanConflictException("Invalid idempotency key");
        }
        String operation = hash(key);
        String fingerprint = hash(json.writeValueAsString(arguments));
        return transactions.execute(status -> {
            receipts.purgeExpired(Instant.now());
            var previous = receipts.findById(operation);
            if (previous.isPresent()) {
                WriteReceipt receipt = previous.get();
                if (!receipt.getFingerprint().equals(fingerprint)) {
                    throw new LoanConflictException("Idempotency key already used for a different request");
                }
                return receipt.getResultJson() == null ? null
                        : json.readValue(receipt.getResultJson(), UserDTO.class);
            }
            UserDTO result = action.get();
            receipts.save(new WriteReceipt(operation, fingerprint,
                    result == null ? null : json.writeValueAsString(result), Instant.now().plus(WINDOW)));
            return result;
        });
    }

    private static String hash(String value) {
        try {
            return HexFormat.of().formatHex(MessageDigest.getInstance("SHA-256")
                    .digest(value.getBytes(StandardCharsets.UTF_8)));
        } catch (NoSuchAlgorithmException e) {
            throw new IllegalStateException("SHA-256 unavailable", e);
        }
    }
}
