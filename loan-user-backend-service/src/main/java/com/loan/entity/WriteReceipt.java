package com.loan.entity;

import jakarta.persistence.*;
import lombok.AccessLevel;
import lombok.AllArgsConstructor;
import lombok.Getter;
import lombok.NoArgsConstructor;

import java.time.Instant;

@Entity
@Table(indexes = @Index(columnList = "expires_at"))
@Getter
@NoArgsConstructor(access = AccessLevel.PROTECTED)
@AllArgsConstructor
public class WriteReceipt {
    @Id
    @Column(length = 64)
    private String operationHash;

    @Column(nullable = false, length = 64)
    private String fingerprint;

    @Lob
    private String resultJson;

    @Column(name = "expires_at", nullable = false)
    private Instant expiresAt;
}
