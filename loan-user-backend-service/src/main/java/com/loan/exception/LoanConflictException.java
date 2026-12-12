package com.loan.exception;

public class LoanConflictException extends RuntimeException {
    public LoanConflictException(String message) {
        super(message);
    }
}
