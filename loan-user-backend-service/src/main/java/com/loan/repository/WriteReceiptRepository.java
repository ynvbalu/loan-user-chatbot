package com.loan.repository;

import com.loan.entity.WriteReceipt;
import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.data.jpa.repository.Modifying;
import org.springframework.data.jpa.repository.Query;

import java.time.Instant;

public interface WriteReceiptRepository extends JpaRepository<WriteReceipt, String> {
    @Modifying
    @Query("delete from WriteReceipt r where r.expiresAt <= ?1")
    void purgeExpired(Instant now);
}
